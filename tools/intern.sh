#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# intern.sh <url>: auf dem Echo, von der SD-Karte gestartet: TECHO5 nach main-A installieren. Schreibt nur auf main-A
# und nutzt das vorhandene Dateisystem, weil Amazons U-Boot neuere ext4-Merkmale nicht liest.
set -e
U=$1; D=/run/intern
. /lib/techo5-doppler.sh
E=$(t5_disk MMC)
P=$(grep -l '^PARTNAME=main-A$' /sys/class/block/"$E"p*/uevent); P=${P%/uevent}; P=${P##*/}
[ "$(cat /sys/class/block/$P/size)" = 2097152 ] || { echo "main-A nicht eindeutig: $P"; exit 1; }
grep -q 'techo5.disk=main-A' /proc/cmdline && { echo "läuft selbst von main-A"; exit 1; }
zu() {
	sync; umount $D 2>/dev/null || true
	for d in /sys/class/block/"$E"*; do case $d in *rpmb*) ;; *) blockdev --setro /dev/${d##*/} ;; esac; done
	echo 1 > /sys/block/"$E"/force_ro
	echo "gesperrt: $(cat /sys/class/block/"$E"*/ro | tr -d '\n')"
}
trap zu EXIT
echo 0 > /sys/block/"$E"/force_ro; blockdev --setrw /dev/$E; blockdev --setrw /dev/$P
echo "beschreibbar: $(for d in /sys/class/block/"$E"*; do [ "$(cat $d/ro)" = 0 ] && printf '%s ' ${d##*/}; done)"
for d in /sys/class/block/"$E"*; do
	case ${d##*/} in *rpmb* | "$E" | "$P") continue ;; esac
	[ "$(cat $d/ro)" = 1 ] || { echo "${d##*/} ist nicht gesperrt"; exit 1; }
done
mkdir -p $D; mount -t ext4 -o noatime /dev/$P $D
[ -z "$(ls $D | grep -vE '^(lost\+found|boot|techo5-store|techo5-linux|techo5-addons|misc)$')" ] || { echo "main-A enthält Fremdes"; exit 1; }
mkdir -p $D/boot
for f in uImage kernel initrd; do wget -q -O $D/boot/$f $U/$f; done
N=$D/techo5-store/techo5; rm -rf "${N:?}"; mkdir -p $N/slots/a $N/slots/b
wget -q -O /run/techo5/card/techo5/rootfs-intern.tgz $U/rootfs.tgz
for s in a b; do tar -xzf /run/techo5/card/techo5/rootfs-intern.tgz -C $N/slots/$s; done
rm -f /run/techo5/card/techo5/rootfs-intern.tgz
for s in a b; do [ -x $N/slots/$s/sbin/init ] || { echo "Slot $s unvollständig"; exit 1; }; echo good > $N/slots/$s.state; done
echo a > $N/active; : > $N/.techo5-store
rm -rf "${D:?}/techo5-linux" "${D:?}/misc" "${D:?}/techo5-addons"
tar -C /data -cf - misc techo5-linux techo5-addons | tar -xf - -C $D
chmod 700 $D/techo5-store $N $D/techo5-linux
sync; wget -q -O /tmp/SUMS $U/SUMS
echo 3 > /proc/sys/vm/drop_caches
(cd $D/boot && grep -v rootfs /tmp/SUMS | sha256sum -c)
ls -la $D $D/boot $N/slots; df -h $D | tail -1
