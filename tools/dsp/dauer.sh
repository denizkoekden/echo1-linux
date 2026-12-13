#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# dauer.sh <raw-Datei> [minuten]: Aufnahme und Wiedergabe gleichzeitig; jede Minute Mikrofonrate, DSP-Zustand, Speicher, eMMC-Schreibzaehler
Z=/dev/shm/BMicsOut.shm; n=${2:-30}; W=
z() { hexdump -s 16 -n 4 -e '1/4 "%u"' $Z; }
u() { cut -d' ' -f1 /proc/uptime; }
e() { awk '{print $5}' /sys/block/mmcblk1/stat; }
c() { LD_LIBRARY_PATH= chroot /stock "$@"; }
[ -s "$1" ] || { echo "Datei fehlt"; exit 1; }
killall watchdog 2>/dev/null; watchdog -T 60 -t 15 /dev/watchdog	# Haenger = Neustart statt Stillstand
chroot /stock /bin/sh -c 'cat > /tmp/dauer.raw' < "$1"; c rm -f /tmp/ton.fifo /tmp/dauer.n; c mkfifo /tmp/ton.fifo
c /usr/local/bin/lipc-send-event com.doppler.player AudioPlayerStateChanged -i 1
c /usr/local/bin/shmq_tool -m 3 -S /QSpeakerIn.shm -w 4608 -i /tmp/ton.fifo > /tmp/dauer-ton.log 2>&1 & W=$!
c /bin/sh -c 'i=0; while [ $i -lt 100000 ]; do cat /tmp/dauer.raw || exit; i=$((i+1)); echo $i > /tmp/dauer.n; done > /tmp/ton.fifo' & F=$!
trap 'kill $F $W 2>/dev/null; killall shmq_tool 2>/dev/null; c /usr/local/bin/lipc-send-event com.doppler.player AudioPlayerStateChanged -i 0; killall watchdog; echo DAUER-ENDE' EXIT
sleep 3; a=$(z); t=$(u); t0=$t; g=0; g0=0; e0=$(e); p=$(pidof audioproxyd); echo "Start audioproxyd $p, Werte $a, eMMC-Schreibzaehler $e0"
i=1; while [ $i -le $n ]; do
	for k in 1 2 3 4 5 6; do sleep 10; b=$(z); v=$(u); g=$((g + (b - a + 1048576) % 1048576)); a=$b; done	# Ring laeuft alle 65,5 s um
	q=$(pidof audioproxyd)
	echo "Min $i: $(awk "BEGIN{printf \"%.1f Werte/s, gesamt %.1f\", ($g-$g0)/($v-$t), $g/($v-$t0)}") Durchlauf $(c cat /tmp/dauer.n) frei $(awk '/MemAvailable/{print $2}' /proc/meminfo) kB MMU $(devmem 0x5d000018) Takt $(devmem 0x48004024)"
	[ "$q" = "$p" ] && kill -0 $W 2>/dev/null || { echo "ABBRUCH: audioproxyd '$q', Wiedergabe $(kill -0 $W 2>/dev/null && echo laeuft || echo beendet)"; break; }
	g0=$g; t=$v; i=$((i+1)); done
echo "eMMC-Schreibzaehler vorher $e0, nachher $(e)"
