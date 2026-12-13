#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""roh.py [ms] [ordner] [Mics,Processed,Reference]: Amazons eingebaute Rohaufnahme (max. 4000 ms) auslösen und die genannten WAVs über die
Konsole holen. Mics = 7 Mikrofone roh (mikros.wav), Processed = DSP-Ausgang, Reference = Lautsprechersignal 48 kHz."""
import base64, gzip, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sende import send, since, size, wait
from logputz import putzen

ms = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
ordner = sys.argv[2] if len(sys.argv) > 2 else "."
arten = sys.argv[3].split(",") if len(sys.argv) > 3 else ["Mics"]
for i, art in enumerate(arten):
    p = size()
    start = f"c /usr/local/bin/lipc-set-prop com.doppler.audio capture {ms}; sleep {ms // 1000 + 3}; " if i == 0 else ""
    send("c() { LD_LIBRARY_PATH= chroot /stock \"$@\"; }; " + start + "c ls -la /tmp/ | grep rawC; "
         f"c cat /tmp/rawCapture{art}.wav | gzip -9 | base64; echo ENDE''ROH")
    gut = wait(p, "^ENDEROH", 120 + ms // 10)
    t = since(p); putzen()
    if not gut: sys.exit("Zeitlimit\n" + t[-300:])
    if i == 0: print("\n".join(l for l in t.splitlines() if "rawCapture" in l and "rw" in l))
    z = [l for l in t.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]{4,76}", l) and l != "ENDEROH"]
    ziel = os.path.join(ordner, "mikros.wav" if art == "Mics" else art.lower() + ".wav")
    open(ziel, "wb").write(gzip.decompress(base64.b64decode("".join(z))))
    print(ziel, os.path.getsize(ziel), "Byte")
