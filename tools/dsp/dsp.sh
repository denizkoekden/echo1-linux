#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# dsp.sh an|idle|zaehler|aus : IVA2 (C64x+) unter Mainline von Hand, Folgen nach docs/dsp-analyse.md Abschnitt 8
r() { devmem $1 32; }
w() { devmem $1 32 $2; }
muss() { # Name Register Maske Soll: bis 1 s warten, sonst Abbruch
	i=0; while [ $(( $(r $2) & $3 )) -ne $(( $4 )) ]; do
		i=$((i+1)); [ $i -gt 20 ] && { echo "FEHLER $1: $2=$(r $2)"; exit 1; }; usleep 50000; done
	echo "ok $1: $2=$(r $2)"; }
case $1 in
an)
	for s in /sys/devices/system/cpu/cpu0/cpuidle/state[2-9]; do echo 1 > $s/disable; done
	w 0x48004048 0; w 0x48004000 0; w 0x48306050 7; w 0x48004034 0
	w 0x48004004 0x17; muss "DPLL2 gelockt" 0x48004024 1 1
	w 0x483060e0 $(( $(r 0x483060e0) | 0x300003 )); w 0x48004048 2
	muss "Domain ein" 0x483060e4 3 3
	w 0x48004048 0; w 0x48004000 1; w 0x48306058 0x200; w 0x48306050 5
	muss "MMU-Reset geloest" 0x48306058 0x200 0x200
	muss "IVA2 erreichbar" 0x48004020 1 0 ;;
idle)
	w 0x48306050 5; w 0x48002400 0; w 0x48002404 1
	muss "vorher nicht im Standby" 0x48004020 1 0
	w 0x48306050 4; muss "DSP hat IDLE ausgefuehrt" 0x48004020 1 1
	w 0x48306050 5; muss "wieder im Reset" 0x48004020 1 0 ;;
zaehler)
	w 0x48306050 5; w 0x5d000010 2; muss "MMU-Reset fertig" 0x5d000014 1 1
	w 0x5d000010 1; w 0x5d000058 0x8fe0000c; w 0x5d00005c 0x8fe00140
	w 0x5d000050 0x400; w 0x5d000054 1; w 0x5d000044 2
	a=0x8fe00000
	for x in 0x0000102a 0x0047f06a 0x02008028 0x0247f068 0x02800028 0 0 0 \
		 0x028000d0 0x02900274 0x00000362 0x00008000 0 0 0 0; do
		w $a $x; [ $(( $(r $a) )) -eq $((x)) ] || { echo "FEHLER RAM $a"; exit 1; }
		a=$(printf 0x%x $((a+4))); done
	w 0x8fe00100 0; echo "im Reset: $(r 0x8fe00100) $(usleep 200000; r 0x8fe00100)"
	w 0x48002400 0x8fe00000; w 0x48002404 0; w 0x48306050 4
	for i in 1 2 3 4; do echo "laeuft: $(r 0x8fe00100)"; sleep 1; done
	echo "MMU-Status $(r 0x5d000018) Fehleradresse $(r 0x5d000048)"
	w 0x48306050 5; echo "Reset: $(r 0x8fe00100) $(usleep 200000; r 0x8fe00100)" ;;
aus)
	w 0x48306050 7; w 0x48002404 1; w 0x48002400 0; w 0x48004000 0
	w 0x483060e0 0x00ff0f05; w 0x48004034 1; w 0x48004048 1
	for s in /sys/devices/system/cpu/cpu0/cpuidle/state[2-9]; do echo 0 > $s/disable; done
	echo aus ;;
esac
