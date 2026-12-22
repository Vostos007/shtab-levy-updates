"""Black-box checks for public releases. Never print device contents."""
import base64
import functools
import hashlib
import json
import os
import re
import subprocess as sp
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = "Vostos007/shtab-levy-updates"
PACKAGE = "fr.vostos.shtablevy"
SIGNER = "a9e398c64c74dc647401ece639885f08681ea5f74e9b7288ba7ba9b01a5fee84"
SDK = Path(os.environ["ANDROID_HOME"]) / "build-tools/36.0.0"


def run(*args):
    return sp.check_output(args, timeout=150)


def download(url):
    return run("curl", "-q", "--proto", "=https", "--proto-redir", "=https",
               "-fsSL", "--retry", "3", "--max-time", "90", url)


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def verify():
    if os.getenv("RUNNER_ENVIRONMENT") == "github-hosted":
        releases = json.loads((Path(os.environ["RUNNER_TEMP"]) / "releases.json").read_bytes())
    else:
        releases = json.loads(download(f"https://api.github.com/repos/{REPO}/releases?per_page=20"))
    current, old = [r for r in releases if not r["draft"] and not r["prerelease"]][:2]
    tag = os.getenv("RELEASE_TAG")
    require(not tag or current["tag_name"] == tag, "Unexpected latest release")
    base = f"https://github.com/{REPO}/releases"
    previous = 0
    for release, path in [(old, "old.apk"), (current, "new.apk")]:
        tag = release["tag_name"]
        require(re.fullmatch(r"v\d+\.\d+\.\d+", tag), "Invalid release tag")
        asset, = release["assets"]
        require(asset["name"] == "Shtab-Levy.apk", "Unexpected asset")
        data = download(f"{base}/download/{tag}/Shtab-Levy.apk")
        require("sha256:" + hashlib.sha256(data).hexdigest() == asset["digest"], "Digest mismatch")
        Path(path).write_bytes(data)
        cert = run(SDK / "apksigner", "verify", "--print-certs", path).decode()
        require(re.findall(r"^Signer #\d+ certificate SHA-256 digest: (.+)$", cert, re.M) == [SIGNER], "Unexpected signer")
        info = run(SDK / "aapt", "dump", "badging", path).decode().splitlines()[0].split("'")
        require(info[1] == PACKAGE and info[5] == tag[1:] and int(info[3]) > previous, "Version mismatch")
        previous = int(info[3])
        print("Verified", tag, flush=True)
    require(download(f"{base}/latest/download/Shtab-Levy.apk") == data, "Latest link mismatch")


def shell(*args):
    return run("adb", "shell", *args).decode().strip()


@functools.lru_cache(maxsize=1)
def android_15():
    return shell("getprop", "ro.build.version.sdk") == "35"


def snapshot():
    if android_15():
        # The API 35 shell dumper can crash in Binder teardown. Require a
        # complete, successful instrumentation result from the live window.
        result = shell("am", "instrument", "-w", "-r", "example.capture/.Capture")
        tree = re.search(r"^INSTRUMENTATION_RESULT: tree=(\S+)$", result, re.M)
        failure = re.search(r"^INSTRUMENTATION_RESULT: failure=([A-Za-z]{1,48})$", result, re.M)
        require(not failure and tree and result.endswith("INSTRUMENTATION_CODE: -1"),
                "UI capture failed: " + (failure[1] if failure else "invalid instrumentation response"))
        return ET.fromstring(base64.b64decode(tree[1], validate=True))


    # A failed dump can exit zero and leave an earlier XML file in place.
    for attempt in range(2):
        path = f"/data/local/tmp/view-{uuid.uuid4().hex}.xml"
        try:
            result = shell("uiautomator", "dump", path)
            if path not in result and not attempt:
                print("UI tree not ready; requesting a fresh snapshot", flush=True)
                time.sleep(2)
                continue
            require(path in result, "No new UI snapshot")
            return ET.fromstring(run("adb", "exec-out", "cat", path))
        except sp.CalledProcessError as error:
            if error.returncode != 137 or attempt:
                raise
            events = shell("logcat", "-b", "events", "-d", "-s", "am_kill")
            print("UI capture killed; recorded kills mentioning uiautomator:",
                  sum("uiautomator" in line for line in events.splitlines()), flush=True)
            time.sleep(2)
        finally:
            shell("rm", "-f", path)


def focus_state(dump, home):
    # Never publish window titles, device contents or raw dumps.
    window = next((line for line in dump.splitlines() if "mCurrentFocus=" in line), "")
    if "Window{" not in window:
        return "missing"
    if "Application Not Responding" in window or "Application Error" in window:
        return "system-error"
    if PACKAGE + "/" in window:
        return "app"
    if "FallbackHome" in window or "googlesdksetup" in window:
        return "setup"
    if home and home + "/" in window:
        return "home"
    if "StatusBar" in window or "NotificationShade" in window or "Keyguard" in window:
        return "system-ui"
    if "permissioncontroller" in window:
        return "permission"
    return "other"


def wait_for_home():
    # Boot completion and package availability precede the launcher on fresh images.
    # This gate runs only before the first launch, never on a running app.
    deadline = time.monotonic() + 60
    samples = {}
    previous = None
    while time.monotonic() < deadline:
        home = None
        if shell("settings", "get", "secure", "user_setup_complete") == "1":
            resolved = shell("cmd", "package", "resolve-activity", "--brief",
                             "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME")
            match = re.search(r"^([\w.]+)/[\w.$]+$", resolved, re.M)
            if match:
                home = match[1]
        dump = shell("dumpsys", "window")
        state = focus_state(dump, home)
        if state == "home" and not any("mFocusedApp=" in line and home + "/" in line
                                       for line in dump.splitlines()):
            state = "transition"
        samples[state] = samples.get(state, 0) + 1
        require(state != "system-error", "Android system error before launch")
        if state == "home" and previous == home:
            print("Launcher samples", samples, flush=True)
            return home
        previous = home if state == "home" else None
        time.sleep(0.35)
    raise SystemExit(f"Launcher did not settle: {samples}")


def wait_for_focus(home=None):
    # Observe the original launch only. Never dismiss an overlay or relaunch.
    deadline = time.monotonic() + 20
    stable = 0
    samples = {"missing": 0, "other": 0, "app": 0}
    while time.monotonic() < deadline:
        state = focus_state(shell("dumpsys", "window"), home)
        samples[state] = samples.get(state, 0) + 1
        require(state != "system-error", "Android system error during launch")
        stable = stable + 1 if state == "app" else 0
        if stable == 2:
            print("Focus samples", samples, flush=True)
            return
        time.sleep(0.35)
    raise SystemExit(f"Application focus did not settle: {samples}")


def launch(errors, home=None):
    result = shell("am", "start", "-W", "-S", "-n", PACKAGE + "/.MainActivity")
    require("Status: ok" in result, "Launch failed")
    wait_for_focus(home)
    pss = re.search(r"TOTAL PSS:\s*(\d+)", shell("dumpsys", "meminfo", PACKAGE))
    elapsed = re.search(r"TotalTime:\s*(\d+)", result)
    require(pss and elapsed, "Missing launch measurements")
    for _ in range(5):
        root = snapshot()
        nodes = list(root.iter("node"))
        buttons = [n for n in nodes if n.get("package") == PACKAGE and
                   n.get("clickable") == n.get("enabled") == "true" and n.get("class") != "android.webkit.WebView"]
        if buttons:
            w, h = map(int, os.environ["SIZE"].split("x"))
            invalid = []
            for n in buttons:
                x, y, r, b = map(int, re.findall(r"-?\d+", n.get("bounds")))
                if not (0 <= x < r <= w and 0 <= y < b <= h):
                    invalid.append((x, y, r, b))
            if not invalid:
                break
            print("Invalid bounds", invalid[:5], flush=True)
        print("Nodes", len(nodes), "WebViews", sum(n.get("class") == "android.webkit.WebView" for n in nodes),
              "clickable", sum(n.get("clickable") == "true" for n in nodes))
        time.sleep(2)
    if not buttons:
        errors.append("Missing interactive controls")
    elif invalid:
        errors.append("Invalid control bounds")
    print("Launch ms", elapsed[1], "PSS KiB", pss[1], "controls", len(buttons), flush=True)



def control(label=None, widget=None):
    # Wait only for rendering. Never repeat an input or expose the UI dump.
    for _ in range(6):
        for node in snapshot().iter("node"):
            if node.get("package") != PACKAGE or node.get("enabled") != "true":
                continue
            if label and label != node.get("text"):
                continue
            if widget and node.get("class") != "android.widget." + widget:
                continue
            x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
            if x >= 0 and y >= 0 and r > x and b > y:
                return str((x + r) // 2), str((y + b) // 2)
        time.sleep(1)
    raise SystemExit("Missing accessible control: " + (label or widget))


def tap(label):
    shell("input", "tap", *control(label))


def seed_calendar():
    tap("Later")
    tap("Calendar")
    shell("input", "tap", *control(widget="EditText"))
    time.sleep(1)
    shell("input", "text", "QAEvent")
    control("QAEvent", "EditText")
    if "mInputShown=true" in shell("dumpsys", "input_method"):
        shell("input", "keyevent", "4")
        control("QAEvent", "EditText")
    tap("Add")
    control("Delete event: QAEvent", "Button")
    print("Accessible calendar and keyboard entry passed", flush=True)


def check_calendar():
    tap("Calendar")
    control("Delete event: QAEvent", "Button")


def offline_restart(errors):
    shell("cmd", "connectivity", "airplane-mode", "enable")
    shell("svc", "wifi", "disable")
    require(shell("settings", "get", "global", "airplane_mode_on") == "1", "Offline mode failed")
    shell("am", "force-stop", PACKAGE)
    launch(errors)
    check_calendar()
    shell("settings", "put", "system", "accelerometer_rotation", "0")
    shell("settings", "put", "system", "user_rotation", "1")
    try:
        for _ in range(6):
            if snapshot().get("rotation") == "1":
                break
            time.sleep(1)
        else:
            raise SystemExit("Landscape not reached")
        control("Calendar")
    finally:
        shell("settings", "put", "system", "user_rotation", "0")
    control("Calendar")
    print("Offline restart, retained calendar entry and rotation passed", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        verify()
        if sys.argv[1:] == ["verify"]:
            sys.exit(0)
        require(os.getenv("RUNNER_ENVIRONMENT") == "github-hosted" and
                shell("getprop", "ro.kernel.qemu") == "1", "Disposable emulator required")
        print("Guest RAM KiB", shell("cat", "/proc/meminfo").split()[1], flush=True)
        shell("input", "keyevent", "KEYCODE_WAKEUP")
        shell("wm", "dismiss-keyguard")
        wait_for_home()
        shell("wm", "size", os.environ["SIZE"])
        shell("wm", "density", os.environ["DENSITY"])
        errors = []
        run("adb", "install", "old.apk")
        launch(errors, wait_for_home())
        extended = android_15()
        if extended:
            seed_calendar()
        run("adb", "install", "-r", "new.apk")
        launch(errors)
        if extended:
            check_calendar()
            offline_restart(errors)
        shell("cmd", "uimode", "night", "yes")
        launch(errors)
        shell("settings", "put", "system", "font_scale", "1.3")
        launch(errors)
        require(PACKAGE.encode() not in run("adb", "logcat", "-b", "crash", "-d"), "App crash")
        require(not errors, ", ".join(errors))
