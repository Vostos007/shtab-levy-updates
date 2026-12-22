#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(adb shell getprop ro.kernel.qemu)" = 1
test "$(adb shell getprop ro.build.version.sdk)" = 35
build="$ANDROID_HOME/build-tools/36.0.0"
platform="$ANDROID_HOME/platforms/android-36/android.jar"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
javac --release 17 -cp "$platform" -d "$out" Capture.java
"$build/d8" --min-api 35 --lib "$platform" --output "$out" "$out/example/capture/Capture.class"
"$build/aapt2" link -I "$platform" --manifest AndroidManifest.xml -o "$out/test.apk"
zip -qj "$out/test.apk" "$out/classes.dex"
# Only this temporary test helper uses the throwaway signing identity.
export TEMP_PASS="$(openssl rand -hex 24)"
keytool -genkeypair -alias test -keystore "$out/test.p12" -storepass:env TEMP_PASS \
  -keyalg RSA -validity 1 -dname CN=Emulator
"$build/apksigner" sign --ks "$out/test.p12" --ks-pass env:TEMP_PASS "$out/test.apk"
adb install "$out/test.apk"
