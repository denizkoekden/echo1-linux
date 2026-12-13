#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# eMMC (mmcblk1, nur lesend) -> gzip-Teile auf SD, danach Gegenprobe
set -o pipefail
O=/mnt/sd/emmc
mkdir -p $O && cd $O || exit 1
[ "$(cat /sys/block/mmcblk1/device/type)" = MMC ] || exit 1
one() {
	rm -f /tmp/h $1.gz.*; mkfifo /tmp/h
	sha256sum < /tmp/h > /tmp/$1.src & s=$!
	dd if=/dev/$1 bs=1M 2>/tmp/$1.dd | tee /tmp/h | gzip -1 | split -b 1000m - $1.gz.
	r=$?; wait $s; cut -d' ' -f1 /tmp/$1.src > $1.sha256; sync
	echo "BK $1 rc=$r $(cat $1.sha256)"
	cat /tmp/$1.dd
	echo 3 > /proc/sys/vm/drop_caches
	v=$(cat $1.gz.* | gunzip | sha256sum | cut -d' ' -f1)
	[ $r = 0 ] && [ "$v" = "$(cat $1.sha256)" ] && echo "BK $1 VERIFY OK" || echo "BK $1 VERIFY FAIL $v"
}
for d in mmcblk1boot0 mmcblk1boot1 mmcblk1; do one $d; done
for p in /sys/block/mmcblk1/mmcblk1p*; do echo "${p##*/} $(grep PARTNAME $p/uevent) $(cat $p/start) $(cat $p/size)"; done > parts.txt
cat /sys/block/mmcblk1/size > size.txt
sync; ls -l; df /mnt/sd
echo "=== BACKUP DONE ==="
