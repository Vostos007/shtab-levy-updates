#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:?Android SDK required}"
build="$sdk/build-tools/36.0.0"
platform="$sdk/platforms/android-36/android.jar"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
python3 -B tests/focus_test.py
for zone in Europe/Paris America/New_York Asia/Tokyo; do
  TZ="$zone" node --test tests/dates.test.cjs
done
mkdir -p "$out/classes" "$out/assets"
javac --release 17 -cp "$platform" -d "$out/classes" java/*.java tests/*.java demo/Demo.java
java -cp "$out/classes" fr.vostos.shtablevy.UsageWindowTest
cp web/dates.js demo/index.html "$out/assets"
"$build/d8" --min-api 24 --lib "$platform" --output "$out" "$out"/classes/{fr/vostos/shtablevy,example/localdates}/*.class
"$build/aapt2" link -I "$platform" --manifest demo/AndroidManifest.xml -A "$out/assets" -o "$out/base.apk"
zip -qj "$out/base.apk" "$out/classes.dex"
"$build/zipalign" -f 4 "$out/base.apk" "$out/demo.apk"
"$build/aapt" dump badging "$out/demo.apk" | sed -n "1p"
chrome="${CHROMIUM_PATH:-google-chrome}"
{
  echo '<!doctype html><body><button>Check</button><script>const audit='
  cat web/geometry.js
  echo ';if(!audit().issues.length){document.body.style.width="200vw";if(audit().issues.length)document.title="geometry-ok"}</script>'
} >"$out/geometry.html"
"$chrome" --headless --disable-gpu --user-data-dir="$out/chrome" --dump-dom "file://$out/geometry.html" >"$out/result"
grep -Fq '<title>geometry-ok</title>' "$out/result"
