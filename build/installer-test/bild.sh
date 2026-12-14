#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bild.sh: eMMC- und Kartenabbild für den Installationstest nach build/out/qemu bauen (macOS). Das eMMC-Abbild ist eine
# Kopie des eigenen Backups mit Adressen und Amazons Software: bleibt lokal.
set -eo pipefail
cd "$(dirname "$0")/../.."
B=${1:-backup/emmc-2026-12-12} Q=build/out/qemu C=techo5/out/image/karte; mkdir -p $Q
python3 - $B $Q/emmc.orig <<'P'
import gzip,sys,glob,hashlib
b,o=sys.argv[1:]; N=0
with open(o,'wb') as f:
    for n,size in (('mmcblk1boot0',4<<20),('mmcblk1boot1',4<<20),('mmcblk1',4<<30)):
        class R:
            def __init__(s,l): s.l=[open(x,'rb') for x in l]
            def read(s,k=-1):
                while s.l:
                    d=s.l[0].read(k)
                    if d: return d
                    s.l.pop(0)
                return b''
        h=hashlib.sha256(); p=f.tell(); k=0
        with gzip.GzipFile(fileobj=R(sorted(glob.glob(f'{b}/{n}.gz.*')))) as g:
            while d:=g.read(1<<20):
                h.update(d); k+=len(d)
                if d.count(0)==len(d): f.seek(len(d),1)
                else: f.write(d)
        assert h.hexdigest()==open(f'{b}/{n}.sha256').read().split()[0],n
        assert k<=size; print(n,k,'richtig'); f.truncate(p+size); f.seek(p+size)
P
rm -f $Q/sd.dmg; hdiutil create -quiet -size 4g -layout MBRSPUD -fs "MS-DOS FAT32" -volname T5 -type UDIF $Q/sd.dmg
M=$(mktemp -d); D=$(hdiutil attach -nobrowse -mountpoint $M $Q/sd.dmg | awk 'NR==1{print $1}')
cp -R -X $C/ $M/; sync; hdiutil detach -quiet $D; mv $Q/sd.dmg $Q/sd.orig; ls -la $Q
