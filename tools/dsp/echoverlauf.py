#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""echoverlauf.py [dBFS] [ohne]: 20 s Rauschen auf dem Echo, zeitlicher Verlauf am DSP-Ausgang (BMicsOut) je Band in dB.
ohne = dem DSP die Wiedergabe nicht melden (macht am Ausgang keinen messbaren Unterschied)."""
import array, os, re, subprocess, sys, tempfile, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [hier, os.path.join(hier, "..")]
from rauschen import rauschen
from sende import send, since, size, wait
from spektren import BAND, baender

z = [x for x in sys.argv[1:] if x != "ohne"]; db = float(z[0]) if z else -45; ohne = "ohne" in sys.argv
L = "LD_LIBRARY_PATH= chroot /stock /usr/local/bin/lipc-set-prop com.doppler.audio debug "
with tempfile.TemporaryDirectory() as o:
    q = o + "/t.raw"; open(q, "wb").write(rauschen(20, db).tobytes())
    r = subprocess.run([hier + "/schub.sh", q, "/kit/t20.raw"], capture_output=True, text=True)
    if "-- Treffer" not in r.stdout: sys.exit("Übertragung: " + r.stdout)
    p = size(); send(L + f"aecgainon; {'STUMM=1 ' if ohne else ''}/kit/ton.sh /kit/t20.raw; " + L + "aecgainoff; echo ENDE''E"); wait(p, "ENDEE", 60); t = since(p)
    for m in re.findall(r"DSP:Log:msg=\d+\t?([^\n]*(?:AEC|Playing|Under)[^\n]*)", t)[:30]: print("DSP:", m)
    subprocess.run([sys.executable, hier + "/aufnahme.py", "24", o + "/b.wav"], check=True, stdout=subprocess.DEVNULL)
    w = wave.open(o + "/b.wav"); a = array.array("h", w.readframes(10 ** 8))
print("Sek.   " + " ".join(f"{x}-{y}".rjust(10) for x, y in BAND))
for i in range(0, 24, 2): print(f"{i:4d}   " + " ".join(f"{v:10.1f}" for v in baender(a[i * 16000:(i + 2) * 16000], 16000).values()))
