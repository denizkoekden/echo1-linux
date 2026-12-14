#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# doppler-image.sh: Rootfs aus den lokalen Zweigen bauen (Daemon aus techo5-Zweig image-test)
set -eo pipefail
cd "$(dirname "$0")/../techo5/techo5"
zweig() { git rev-parse -q --verify "$1" >/dev/null && echo "$1" || echo "origin/$1"; } # lokal oder aus dem Klon des Forks
git branch -f image-test doppler; git switch -q image-test; git merge -q --no-edit "$(zweig led-open-files)"; git merge -q --no-edit "$(zweig sendspin-pace)"
(cd echod && GOOS=linux GOARCH=arm GOARM=7 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -tags dot,doppler -o ../../techo5-dot/bin/echod-doppler ./cmd/echod)
git switch -q doppler
cd ../techo5-dot
git checkout "$(zweig dbus-pins)" -- tools/linux/packages-bt.txt tools/linux/packages-rescue.txt
python3 tools/linux/build-dot-rootfs.py --board doppler --daemon bin/echod-doppler --release v0.0.0-doppler --out build/techo5-doppler-rootfs.tar.gz | tail -1
git checkout doppler -- tools/linux/packages-bt.txt tools/linux/packages-rescue.txt
