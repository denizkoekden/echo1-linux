#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# stock.sh an|shm|dienste|audio|aus : Amazons System (main-B, nur lesend) mit RAM-Schicht als Chroot /stock
S=/stock; K=$(uname -r); B=/usr/local/bin
ch() { LD_LIBRARY_PATH= chroot $S "$@"; }
takt() {	# takt <MHz>: DPLL2 neu einstellen, nur bei DSP im Reset. 660 braucht 1,325 V, VDD1 steht auf 1,35 V
	case $1 in 520) m=325 n=11;; 660) m=550 n=15;; *) echo "Takt $1 nicht vorgesehen"; return 1;; esac
	[ $(($(devmem 0x48306050) & 7)) = 7 ] || { echo "FEHLER: DSP nicht im Reset, Takt bleibt"; return 1; }
	c=$(($(devmem 0x48004004) & ~7))
	devmem 0x48004004 32 $((c | 5)); i=0	# Bypass
	while [ $(($(devmem 0x48004024) & 1)) = 1 ] && [ $i -lt 20 ]; do usleep 10000; i=$((i+1)); done
	devmem 0x48004040 32 $((($(devmem 0x48004040) & ~0x7ff7f) | m << 8 | n)); devmem 0x48004044 32 1
	devmem 0x48004004 32 $((c | 7)); i=0	# neu einrasten
	while [ $(($(devmem 0x48004024) & 1)) = 0 ] && [ $i -lt 20 ]; do usleep 10000; i=$((i+1)); done
	v=$(devmem 0x48004040); echo "DSP-Takt $((19200 * ((v >> 8) & 0x7ff) / ((v & 0x7f) + 1) / 1000)) MHz, eingerastet $(($(devmem 0x48004024) & 1))"
}
case $1 in
an)
	d=/dev/mmcblk1p7
	# Amazons Dienste laufen als root auf dem echten /dev: jede eMMC-Partition muss gesperrt sein
	for b in /sys/block/mmcblk1*; do echo 1 > $b/force_ro; done
	for b in /dev/mmcblk1*; do
		[ -b $b ] || continue
		blockdev --setro $b; [ "$(blockdev --getro $b)" = 1 ] || { echo "FEHLER: $b nicht schreibgeschuetzt"; exit 1; }; done
	mkdir -p /mnt/b /tmp/ov $S /dev/shm
	grep -q ' /dev/shm ' /proc/mounts || mount -t tmpfs shm /dev/shm
	grep -q ' /mnt/b ' /proc/mounts || mount -t ext4 -o ro,noload $d /mnt/b || exit 1
	mkdir -p /tmp/ov/u /tmp/ov/w
	grep -q " $S " /proc/mounts || mount -t overlay -o lowerdir=/mnt/b,upperdir=/tmp/ov/u,workdir=/tmp/ov/w ov $S || exit 1
	for m in dev proc sys; do grep -q " $S/$m " /proc/mounts || mount --rbind /$m $S/$m; done
	mkdir -p $S/lib/modules/$K $S/var/run $S/var/local/system
	cp /kit/cmemk.ko /kit/dsplinkk.ko /kit/lpm_omap3530.ko $S/lib/modules/$K/
	grep -q '^cmemk' /proc/modules || insmod /kit/cmemk.ko phys_start=0x8D800000 phys_end=0x8DA00000 allowOverlap=1 useHeapIfPoolUnavailable=1
	grep -q '^dsplinkk' /proc/modules || insmod /kit/dsplinkk.ko
	grep -q '^lpm_omap3530' /proc/modules || insmod /kit/lpm_omap3530.ko
	grep -q '^stockabi' /proc/modules || insmod /kit/stockabi.ko
	mkdir -p $S/var/volatile/tmp $S/mnt/volatile/tmp $S/var/run/dbus; [ -S /dev/log ] || syslogd -C512
	if [ ! -S $S/var/run/dbus/system_bus_socket ]; then
		rm -f $S/var/run/dbus/pid; ch chown messagebus:messagebus /var/run/dbus; ch dbus-uuidgen --ensure; ch dbus-daemon --system --fork; fi
	ls -la /dev/cmem /dev/dsplink /dev/lpm0; grep " $S\| /mnt/b" /proc/mounts ;;
shm)	# wie etc/init/audio-shm-main.conf
	for a in "QSpeakerIn 95232" "QEarconIn 16000" "AudiodCmd 3000"; do set -- $a; ch $B/shmq_tool -m 0 -S /$1.shm -n $2; done
	for a in "BMicsOut 1048575" "BPhoneMic 16000" "BRemoteMic 16000" "BVoIPMic 16000"; do set -- $a; ch $B/shmbuf_tool -m 0 -S /$1.shm -n $2; done
	ch $B/shmbuf_tool -m 0 -S /BPlaybackAvgPower.shm -s 4 -n 50
	ch $B/shmbuf_tool -m 0 -S /BTraitReport.shm -s 24 -n 128
	ch $B/shmbuf_tool -m 0 -S /BAsrMetadata.shm -s 1 -n 131072
	ls -la /dev/shm ;;
dienste)	# LIPC und Lautstaerkedienst, die audioproxyd beim Start abfragt
	ch $B/lipc-daemon -e /usr/local/etc/lipc-daemon-events.conf -p /usr/local/etc/lipc-daemon-props.conf >/tmp/lipc.log 2>&1
	ch $B/audioCtrl -f /AudiodCmd.shm >/tmp/actl.log 2>&1 &
	sleep 4; ch $B/lipc-get-prop com.doppler.audiod MainVolume ;;
audio)	# Vordergrund, wie etc/init/audioproxyd-main.conf
	cp /kit/alsaleer.so $S/usr/lib/
	# Codecs einrichten, sonst fehlt den McBSPs der Takt (macht sonst Amazons ALSA-Treiber); Linux-Treiber vorher loesen
	[ -e /sys/bus/i2c/drivers/tlv320aic32x4/2-0018 ] && echo 2-0018 > /sys/bus/i2c/drivers/tlv320aic32x4/unbind
	devmem 0x48002274 32 $(($(devmem 0x48002274) | 0x18))	# McBSP1: Empfangstakt und -rahmen von CLKX/FSX
	takt ${DSPTAKT:-660}
	/kit/codec an || exit 1
	/kit/mikro.sh an
	LD_LIBRARY_PATH= chroot $S /usr/bin/env $UMG LD_PRELOAD=/usr/lib/alsaleer.so $B/audioproxyd -s2 -c2 -i /QSpeakerIn.shm -i /QEarconIn.shm -o /BMicsOut.shm -o /BPhoneMic.shm -o /BVoIPMic.shm \
		-t /BTraitReport.shm -r /BPlaybackAvgPower.shm ;;
takt) takt $2 ;;
aus)
	for m in sys proc dev; do umount -l $S/$m; done; umount $S; umount /mnt/b ;;
esac
