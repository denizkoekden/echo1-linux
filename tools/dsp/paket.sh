#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# paket.sh [karte]: nur eigene bzw. TI-Dateien, nichts von Amazon (Firmware kommt von main-B). DSP-Dateien packen, auf den Echo nach /kit schieben, mit "karte" zusaetzlich als DSP.TGZ auf die SD-Karte
cd "$(dirname "$0")/../.." || exit 1
O=build/out/dspmod; K=$O/dspkit; rm -rf $K; mkdir -p $K
cp $O/{cmemk,dsplinkk,lpm_omap3530,stockabi}.ko $O/alsaleer.so $O/{fwstart,codec} tools/dsp/{dsp,dump,stock,lauf,mess,mikro,ton,algo,dauer}.sh $K/
chmod 755 $K/*; tar -czf $O/dspkit.tgz -C $K .
python3 tools/sende.py 170 '^\[put\] (OK|.*[Ff]ehl)' "!put $PWD/$O/dspkit.tgz /tmp/d.tgz" | grep '^\[put\] [OF]'
c='tar -xzf /tmp/d.tgz -C /kit'
[ "$1" = karte ] && c="$c; mount /dev/mmcblk0p1 /mnt/sd && cp /tmp/d.tgz /mnt/sd/DSP.TGZ; sync; echo 3 > /proc/sys/vm/drop_caches; sha256sum /tmp/d.tgz /mnt/sd/DSP.TGZ; umount /mnt/sd"
python3 tools/sende.py 60 '^PAKETOK' "$c; echo PAKET''OK"
