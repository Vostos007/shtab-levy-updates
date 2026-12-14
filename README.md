# shtab-levy-updates
Signed Android app updates. Release APKs contain no journal records.

## Components

This repository hosts the public Android download channel and independently tested utilities. Download the [signed application](https://github.com/Vostos007/shtab-levy-updates/releases/latest/download/Shtab-Levy.apk) from Releases. Source archives contain the component demo only.

Run `./check.sh` with Node 22+, JDK 17+, Chrome and Android SDK 36 (Build Tools 36.0.0). Set ANDROID_HOME and optionally CHROMIUM_PATH. Tests exercise date arithmetic, recurring events, browser layout and foreground intervals. The isolated demo uses its own package ID, no network permissions and no production services.

External contributions are closed. Send product feedback through the application settings. Never include personal records.
