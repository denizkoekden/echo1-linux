#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# ton.sh <raw-Datei> [trocken]: 48 kHz stereo s16 über den DSP ausgeben; Verstärker (gpio_129) nur solange an.
# Immer mit -w 4608 schreiben: mit den 256 Byte der Vorgabe entstehen Lücken.
# Wiedergabe melden wie Amazons Player; auf die Echounterdrueckung messbar ohne Wirkung
spielt() { LD_LIBRARY_PATH= chroot /stock /usr/local/bin/lipc-send-event com.doppler.player AudioPlayerStateChanged -i $1; }
pegel() { grep -q '|enable .*out hi' /sys/kernel/debug/gpio && echo an || echo aus; }
aus() { [ -n "$STUMM" ] || spielt 0; devmem 0x49056090 32 0x2; echo "Verstärker $(pegel)"; }	# GPIO5 CLEARDATAOUT, Bit 1
[ -s "$1" ] || { echo "Datei fehlt"; exit 1; }
trap aus EXIT; trap 'exit 1' INT TERM
chroot /stock /bin/sh -c 'cat > /tmp/ton.raw' < "$1"
[ "$2" = trocken ] || devmem 0x49056094 32 0x2	# SETDATAOUT
echo "Verstärker $(pegel)"; [ -n "$STUMM" ] || spielt 1; sleep 1
chroot /stock /usr/local/bin/shmq_tool -m 3 -S /QSpeakerIn.shm -w 4608 -i /tmp/ton.raw
sleep 1	# Rest der Warteschlange (0,5 s) ausspielen
