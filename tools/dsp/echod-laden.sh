#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# echod-laden.sh: techo5/out/echod-doppler.xz seriell auf die SD-Karte des Echo bringen (rund 5 min)
cd "$(dirname "$0")/../.." || exit 1
python3 tools/sende.py 15 'FERTIG=[0-9]' '/kit/techo5.sh aus; echo FERTIG=0' >/dev/null	# echod frisst CPU: 15 statt 40 kB/s
python3 tools/sende.py 700 '^\[put\] (OK|.*[Ff]ehl)' "!put techo5/out/echod-doppler.xz /tmp/e.xz" | tail -2
python3 tools/sende.py 150 'FERTIG=[0-9]' 'killall echod-doppler; sleep 2; umount /mnt/sd; mkdir -p /mnt/sd; mount /dev/mmcblk0p1 /mnt/sd && xz -dc /tmp/e.xz > /mnt/sd/techo5/echod-doppler; sync; umount /mnt/sd; mount -o ro /dev/mmcblk0p1 /mnt/sd; sha256sum /mnt/sd/techo5/echod-doppler; rm /tmp/e.xz; echo FERTIG=$?' | tail -5
shasum -a 256 techo5/out/echod-doppler
