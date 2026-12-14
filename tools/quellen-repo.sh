#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# quellen-repo.sh: eigene Quellen nach quellen-repo/ übernehmen (nur diese Liste), auf Binärdateien und private Angaben prüfen. Committet nichts.
set -eo pipefail
cd "$(dirname "$0")/.."; Z=quellen-repo; mkdir -p $Z
LISTE="build/all.sh build/SHA256SUMS build/in/build.sh build/in/u-boot-sd-1bit.patch build/docker-uboot/Dockerfile build/docker-linux/Dockerfile
build/linux/init build/linux/emmc-backup.sh build/linux74/build.sh build/linux74/config.sh build/linux74/dts build/linux74/patches build/wlan/build.sh
build/dspmod/alsaleer.sh build/dspmod/bau.sh build/dspmod/build.sh build/dspmod/cm.sh build/dspmod/codec.sh build/dspmod/dl.sh build/dspmod/dlapp.sh build/dspmod/dsplink.sh build/dspmod/drv_user.inc
build/dspmod/lpm.sh build/dspmod/mkkbuild.py build/dspmod/port74.py build/dspmod/cmem build/dspmod/lpm_omap3530 build/dspmod/stockabi
build/dsptest build/chroot/alsaleer.c build/installer-test tools"
for o in build tools; do rm -rf "${Z:?}/$o"; done
rsync -aR --exclude __pycache__ --exclude .DS_Store --exclude tools/kx/kx --exclude tools/ramtest/ramtest --exclude tools/wlscan/wlscan $LISTE $Z/
cd $Z
B=$(find build tools -type f -exec sh -c 'file -b --mime-encoding "$1" | grep -q binary && echo "$1"' _ {} \;); [ -z "$B" ] || { echo "Binär: $B"; exit 1; }
if grep -rnIE '192\.168\.[0-9]+\.[0-9]+|([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}|@(gmail|icloud)|psk=.{8}|/Volumes/|/Users/' build tools README.md | grep -vE 'tools/quellen-repo.sh|psk=\{psk\}'; then echo "Private Angaben, siehe oben"; exit 1; fi
git add -A -n . | wc -l
