#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""dsplast.py [sekunden] [ton]: zählt verlorene Mikrofonrahmen ("RxISR Under") und zeigt die DSP-Last. Braucht die Meldungen auf der Konsole
(kein /dev/log). ton = währenddessen /kit/t.raw abspielen."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sende import send, since, size, wait
sek = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 20; p = size()
L = "LD_LIBRARY_PATH= chroot /stock /usr/local/bin/lipc-set-prop com.doppler.audio debug "
send(L + "aecgainoff; " + L + "mipson; " + ("(/kit/ton.sh /kit/t.raw >/dev/null 2>&1) & " if "ton" in sys.argv else "") + f"sleep {sek}; " + L + "mipsoff; echo ENDE''LAST")
wait(p, "ENDELAST", sek + 20); t = since(p)
u = [int(x) for x in re.findall(r"RxISR Under (\d+)", t)]
print(f"{sek} s: {len(u)} Meldungen, Zähler {u[0] if u else '-'} bis {u[-1] if u else '-'}"); print("Last:", re.findall(r"MIPS Avg \d+ Max \d+ periodic Max \d+", t))
for x in sorted(set(re.sub(r"\d+", "#", m) for m in re.findall(r"DSP:Log:msg=\d+\t?(.*)", t)))[:12]: print("  ", x)
