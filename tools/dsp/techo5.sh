#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# techo5.sh afe|an|aus|stand: TECHO5 auf dem Echo 1. afe = DSP-Kette mit kurzer Warteschlange (96 ms) und Lautsprecher-FIFO,
# an = afe, falls noetig, und echod von der SD-Karte (/mnt/sd/techo5), aus = echod beenden
E=/mnt/sd/techo5/echod-doppler; L=/tmp/echod.log; D=/data/misc/echolocal; P=/run/techo5/speaker
c() { LD_LIBRARY_PATH= chroot /stock "$@"; }
afe() {
	killall audioproxyd 2>/dev/null; sleep 2
	/kit/stock.sh an >/dev/null 2>&1; [ -e /dev/shm/BMicsOut.shm ] || /kit/stock.sh shm >/dev/null 2>&1
	rm -f /dev/shm/QSpeakerIn.shm; c /usr/local/bin/shmq_tool -m 0 -S /QSpeakerIn.shm -n 18432
	/kit/lauf.sh 12 > /tmp/lauf.log 2>&1; grep DSP-Takt /tmp/lauf.log | tail -1
	mkdir -p /run/techo5; [ -p $P ] || mkfifo $P
	devmem 0x49056094 32 0x2	# gpio_129 Verstaerker
}
leser() {	# holt den Ton aus der FIFO, startet nach jedem echod-Ende neu
	ps | grep -q '[s]peaker-leser' || sh -c ': speaker-leser; while :; do LD_LIBRARY_PATH= chroot /stock /usr/local/bin/shmq_tool -m 3 -S /QSpeakerIn.shm -w 4608 -i /proc/self/fd/0 < /run/techo5/speaker; sleep 1; done' >/tmp/sq.log 2>&1 &
}
case $1 in
afe) afe; leser ;;
an)
	pidof audioproxyd >/dev/null && [ -p $P ] || afe
	leser
	grep -q ' /mnt/sd ' /proc/mounts || { mkdir -p /mnt/sd; mount -o ro /dev/mmcblk0p1 /mnt/sd || exit 1; }
	mkdir -p $D /data/techo5-linux /run; [ -e $D/models ] || cp -r /mnt/sd/techo5/models $D/
	killall echod-doppler 2>/dev/null; sleep 1
	GOMEMLIMIT=48MiB $E run > $L 2>&1 < /dev/null &
	sleep ${2:-15}; tail -${3:-40} $L | cut -c1-230 ;;
aus) killall echod-doppler ;;
esac
p=$(pidof echod-doppler); [ -n "$p" ] && grep -E 'VmHWM|RssAnon|Threads' /proc/$p/status; grep MemAvail /proc/meminfo; cut -d' ' -f1-3 /proc/loadavg
