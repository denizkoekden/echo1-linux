#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""takt-uboot.py: am Prompt 'uboot >' die CPU-PLL (DPLL1) auf Amazons 1000 MHz stellen. Wirkt bis zum Reset."""
import re, sys, time
from sende import send, since, size, wait


def lies(a):
    p = size()
    send(f"md.l 0x{a} 1")
    wait(p, rf"{a}: [0-9a-f]+ ", 6)
    m = re.search(rf"{a}: ([0-9a-f]+)", since(p))
    return int(m[1], 16) if m else None


send(""); time.sleep(1)
print("vorher", hex(lies("48004904")), hex(lies("48004940")))
p = size()
send("mw.l 0x48004904 0x35; mw.l 0x48004940 0x0012710B; mw.l 0x48004904 0x37")  # Bypass, M 625 / N 11, Lock
time.sleep(1)
print("nachher", hex(lies("48004904")), hex(lies("48004940")), "gesperrt" if lies("48004924") & 1 else sys.exit("PLL nicht eingerastet"))
