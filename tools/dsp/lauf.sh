#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# lauf.sh [sekunden]: Module frisch laden, audioproxyd im Hintergrund starten, danach Protokolle zeigen. Watchdog: Haenger = Neustart nach 60 s, OHNEWD=1 schaltet ihn ab
killall audioproxyd 2>/dev/null; sleep 2; killall -9 audioproxyd 2>/dev/null; sleep 1
for m in lpm_omap3530 dsplinkk cmemk; do rmmod $m 2>/dev/null; done
killall watchdog 2>/dev/null; [ -n "$OHNEWD" ] || watchdog -T 60 -t 15 /dev/watchdog
/kit/stock.sh an >/dev/null 2>&1; [ -e /dev/shm/BMicsOut.shm ] || /kit/stock.sh shm >/dev/null 2>&1; ps | grep -q '[a]udioCtrl' || /kit/stock.sh dienste; dmesg -c >/dev/null; 
{ /kit/stock.sh audio; echo "ENDE $?"; } > /tmp/ap.log 2>&1 < /dev/null &
sleep ${1:-20}; ps | grep '[a]udioproxyd'; tail -60 /tmp/ap.log; echo --- syslog; logread | tail -${2:-30} | cut -c1-260; echo --- dmesg; dmesg | tail -40
r=$(devmem 0x48306050); echo --- RSTCTRL $r
# IVA2-Register nur bei laufendem DSP lesen, sonst L3-Busfehler und Panic
[ $((r)) -lt 5 ] && echo MMU $(devmem 0x5d000018) $(devmem 0x5d000048)
[ $((r)) -lt 5 ] && [ $(($(devmem 0x48004024) & 1)) = 1 ] && echo "DSP-Takt eingerastet" || echo "FEHLER: DSP-Takt nicht eingerastet"
cat /proc/cmem
