#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# mess.sh: Datenfluss des DSP messen (zweimal im Abstand von 2 s)
m() { echo "IRQ $(grep DSPLINK /proc/interrupts | awk '{printf "%s ", $2}') BMicsOut $(md5sum < /dev/shm/BMicsOut.shm | cut -c1-8) SPCR1 $(devmem 0x48074014) SPCR2 $(devmem 0x48074010) SPCR1b $(devmem 0x49022014) IRQST $(devmem 0x480740a0)"; }
m; sleep 2; m
echo "PCR1 $(devmem 0x48074048) RCR2/1 $(devmem 0x48074018)/$(devmem 0x4807401c) MCR1 $(devmem 0x48074034) PCR2 $(devmem 0x49022048) DEVCONF0 $(devmem 0x48002274)"
ls -la /dev/shm/BMicsOut.shm; hexdump -C /dev/shm/BMicsOut.shm | head -${1:-12}
