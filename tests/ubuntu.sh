#!/usr/bin/env bash
# Keep unrelated vendor repositories out of Ubuntu package resolution.
set -euo pipefail
sources=/etc/apt/sources.list.d/ubuntu.sources
test -s "$sources"
apt=(sudo apt-get -o "Dir::Etc::sourcelist=$sources" -o Dir::Etc::sourceparts=-)
"${apt[@]}" update -qq
"${apt[@]}" install -y --no-install-recommends "$@"
