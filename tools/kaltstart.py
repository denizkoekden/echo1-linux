#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kaltstart.py [618|netz] [ohne]: vom Prompt 'uboot >' aus Linux 7.4 (618 = alter 6.18-Kernel, netz = 7.4 mit Netfilter und Bluetooth, noch nie per Kaltstart geprüft) starten und /kit von der Karte auspacken.
Setzt vorher die RAM-Korrektur (sdrc_cke0 auf Modus 0, EMR2 = voller Self-Refresh); 'ohne' laesst sie weg."""
import sys
from sende import send, since, size, wait

FIX = [("mw.w 0x48002262 0x18; mw.l 0x6d00008c 0x20; md.w 0x48002262 1; md.l 0x6d00008c 1", r"6d00008c: 00000020", 10)]
IMG, KIT = ("uImage", "KX.TGZ") if "618" in sys.argv else ("UIMG74N", "K74N.TGZ") if "netz" in sys.argv else ("UIMG74", "K74.TGZ")
for line, pat, t in ([] if "ohne" in sys.argv else FIX) + [(f"fatload mmc 0:1 0x84000000 {IMG}", r"\d+ bytes read", 60), ("bootm 0x84000000", "=== READY ===", 90),
                     (f"mount -o ro /dev/mmcblk0p1 /mnt/sd; mkdir -p /kit; tar -xzf /mnt/sd/{KIT} -C /kit && echo KIT''OK; umount /mnt/sd",
                      "^KITOK", 60)]:
    p = size()
    send(line)
    if not wait(p, pat, t):
        sys.exit(f"hängt bei: {line}\n{since(p)[-2000:]}")
print("Linux läuft, /kit ist da")
