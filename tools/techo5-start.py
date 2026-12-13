#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""techo5-start.py: am Prompt 'uboot >' das TECHO5-Image von der Karte starten (gleiche Schritte wie der Autostart)."""
import sys
from sende import send, since, size, wait

for l, pat, t in [("mw.w 0x48002262 0x18; mw.l 0x6d00008c 0x20; md.l 0x6d00008c 1", r"6d00008c: 00000020", 10),
                  ("fatload mmc 0:1 0x84000000 techo5/uimage", r"\d{7} bytes read", 60),
                  ("fatload mmc 0:1 0x86000000 techo5/initrd", r"4194304 bytes read", 60),
                  ("bootm 0x84000000", r"version +techo5-doppler", 120)]:
    p = size()
    send(l)
    ok = wait(p, pat, t)
    if not ok:
        sys.exit(f"hängt bei: {l}\n{since(p)[-2500:]}")
print("TECHO5 läuft")
print("\n".join(l[:170] for l in since(p).splitlines() if "techo5-doppler" in l or "address" in l))
