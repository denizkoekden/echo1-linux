#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# mikro.sh an|aus|stand: Hardware-Trennung der Mikrofone wie Amazons buttond schalten.
# GPIO-Ausgang (Register 0x3b) der LED-Treiber LP5523: 0x33 = Mikros an (gpio193), 0x35 = Mikros aus (gpio195), 20 ms low
p() { i2cset -y -f 1 $1 0x3b 4; usleep 20000; i2cset -y -f 1 $1 0x3b 5; usleep 20000; }
for a in 0x33 0x35; do i2cset -y -f 1 $a 0x3b 5; done
case $1 in an) p 0x33 ;; aus) p 0x35 ;; esac
# Mute-Leitung gpio_70: high = Mikros frei
grep -q 'mute.* in  hi' /sys/kernel/debug/gpio && echo "Mikrofone AN" || echo "Mikrofone GETRENNT"
