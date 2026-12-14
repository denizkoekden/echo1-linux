#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# doppler-karte.sh: UIMAGE und INITRD nach techo5/out/image bauen (Kernel aus build/out/linux74).
# UIMAGE startet von der Karte, UIMAGE-intern von main-A auf der eMMC. In karte/ liegt dann, was auf eine Installationskarte
# gehört, außer MLO (docs/install-doppler.md in techo5-dot).
set -eo pipefail
cd "$(dirname "$0")/.."
K=build/out/linux74 O=techo5/out/image T=techo5/techo5-dot/tools/linux
W=$(mktemp -d); trap 'rm -rf "${W:?}"' EXIT
mkdir -p $O $W/i/usr/local/sbin $W/i/lib $W/i/bin
cp $T/init-doppler $W/i/init; cp $T/rootfs-doppler/lib/techo5-doppler.sh $W/i/lib/
cp $T/rootfs/usr/local/sbin/slotctl $T/rootfs-doppler/usr/local/sbin/techo5-install $W/i/usr/local/sbin/; cp techo5/techo5-dot/inputs/busybox.static $W/i/bin/
chmod 755 $W/i/init $W/i/bin/* $W/i/usr/local/sbin/*
(cd $W/i && find . | cpio -o -H newc -R 0:0 > ../initrd.cpio 2>/dev/null)
python3 - $W/initrd.cpio $O/INITRD <<'P'
import sys
d=open(sys.argv[1],'rb').read(); n=4<<20; assert len(d)<n
open(sys.argv[2],'wb').write(d.ljust(n,b'\0'))
P
cp $K/ZIMAGE $O/ZIMAGE; cp $K/omap3-echo-m.dtb $O/m.dtb; cp $O/m.dtb $O/sd.dtb
fdtput -t x $O/sd.dtb /chosen linux,initrd-end 0x86400000
python3 tools/mkuimage.py $O/ZIMAGE $O/sd.dtb $W/kopf techo5-doppler
cat $W/kopf $O/ZIMAGE $O/sd.dtb > $O/UIMAGE
cp $O/sd.dtb $W/intern.dtb
fdtput -t s $W/intern.dtb /chosen bootargs "$(fdtget $O/sd.dtb /chosen bootargs) techo5.disk=main-A"
python3 tools/mkuimage.py $O/ZIMAGE $W/intern.dtb $W/kopf techo5-doppler
cat $W/kopf $O/ZIMAGE $W/intern.dtb > $O/UIMAGE-intern
cp $W/initrd.cpio $O/initrd.cpio
# Installationskarte: U-Boot, Kernel und Initrd für den Start, techo5/install für main-A
C=$O/karte; rm -rf "${C:?}"; mkdir -p $C/techo5/install
cp build/out/uboot/misto_sd1bit/u-boot.bin $C/; cp $O/UIMAGE $C/techo5/uimage; cp $O/INITRD $C/techo5/initrd
cp build/out/uboot/uImage $C/techo5/install/uImage; cp $O/UIMAGE-intern $C/techo5/install/kernel; cp $O/INITRD $C/techo5/install/initrd
cp techo5/techo5-dot/build/techo5-doppler-rootfs.tar.gz $C/techo5/install/rootfs.tar.gz
(cd $C/techo5/install && shasum -a 256 uImage kernel initrd rootfs.tar.gz > SHA256SUMS)
ls -laR $O | grep -v '^total'
