"""Run reviewed UI scenarios against the latest signed public package."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

from release import require, verify

HERE = Path(__file__).resolve().parent
CASES = sorted(
    path.name.removesuffix(".py.in") for path in (HERE / "ui").glob("*.py.in")
    if path.name != "support.py.in"
)
require(CASES and all(re.fullmatch("[a-z_]+", case) for case in CASES), "Invalid case list")


def schedule(cases, durations):
    # Both jobs use the same reviewed history. New cases start at the median.
    weights = sorted(durations.values())
    fallback = weights[len(weights) // 2] if weights else 1
    groups = [[], []]
    totals = [0, 0]
    for case in sorted(cases, key=lambda n: (-durations.get(n, fallback), n)):
        index = totals.index(min(totals))
        groups[index].append(case)
        totals[index] += durations.get(case, fallback)
    return groups


def prepare(work):
    web = work / "www"
    web.mkdir()
    with ZipFile(work / "new.apk") as apk:
        for path in apk.namelist():
            if re.fullmatch(r"assets/public/(index.html|[A-Za-z0-9_.-]+\.(js|css))", path):
                dest = web / Path(path).name
                require(not dest.exists(), "Duplicate web file")
                dest.write_bytes(apk.read(path))
    require((web / "index.html").is_file(), "No entry page")
    ids = {}
    for path in web.iterdir():
        for word in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", path.read_text()):
            key = hashlib.sha256(word.encode()).hexdigest()[:20]
            require(ids.setdefault(key, word) == word, "Ambiguous selector")
    tests = work / "cases"
    tests.mkdir()
    (work / "web").mkdir()
    (work / "web/geometry.js").write_bytes((HERE.parent / "web/geometry.js").read_bytes())
    for name in [*(case + ".py" for case in CASES), "support.py", "alignment.js"]:
        template = (HERE / "ui" / (name + ".in")).read_text()
        # Substitute only single identifier tokens available in the verified package.
        data = re.sub(r"@ui_([a-f0-9]{20})", lambda m: ids[m[1]], template)
        require("@ui_" not in data, "Invalid selector reference")
        (tests / name).write_text(data)
    return tests, web


def main():
    require(__debug__ and not os.getenv("PYTHONOPTIMIZE"), "Assertions required")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        os.chdir(work)
        verify()
        tests, web = prepare(work)
        failures = []
        selected = CASES
        shard = os.getenv("UI_SHARD")
        if shard is not None:
            require(shard in ("0", "1"), "Invalid shard")
            history = json.loads((HERE / "ui-duration.json").read_text())
            selected = schedule(CASES, history)[int(shard)]
        started = time.monotonic()
        for case in selected:
            start = time.monotonic()
            try:
                result = subprocess.run(
                    [sys.executable, "-E", "-s", tests / (case + ".py"), web],
                    env={k: os.environ[k] for k in ("PATH", "HOME", "CHROMIUM_PATH", "LANG", "TMPDIR") if k in os.environ},
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300,
                )
                ok = result.returncode == 0
                if not ok:
                    # Only source line numbers from reviewed scripts, never exception text.
                    lines = re.findall(r'File "[^"]*/cases/(?:[a-z_]+)\.py", line ([0-9]{1,5})', result.stderr.decode(errors="replace"))
                    print(case, "lines", *lines[-6:], flush=True)
            except subprocess.TimeoutExpired:
                ok = False
            if not ok:
                failures.append(case)
            print(case, "pass" if ok else "fail", round(time.monotonic() - start, 1), "s", flush=True)
        require(not failures, "Failed checks: " + ", ".join(failures))
        elapsed = round(time.monotonic() - started, 1)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
                print(f"Passed {len(selected)} scenarios in {elapsed} s", file=summary)
        print("UI-SHA256", hashlib.sha256((work / "new.apk").read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
