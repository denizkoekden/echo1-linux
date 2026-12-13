#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""lautsprecher.py [trocken] [pegel_dBFS] [sekunden] [hz]: Testton über den DSP auf dem eingebauten Lautsprecher, Mikrofone messen mit.
trocken = gpio_129 bleibt low. Achtung: Der Ton kann trotzdem hörbar sein (ungeklärt, siehe docs/plan.md). Vorgabe: -40 dBFS, 1 s, 800 Hz."""
import array, cmath, math, os, subprocess, sys, tempfile, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(hier, ".."))
from sende import send, since, size, wait

a = sys.argv[1:]; trocken = "trocken" in a; z = [float(x) for x in a if x != "trocken"] + [None] * 3
db, sek, hz = z[0] if z[0] is not None else -40, z[1] or 1, z[2] or 800
if not -60 <= db <= -20 or sek > 3: sys.exit("Erlaubt: -60 bis -20 dBFS, höchstens 3 s")
amp, n = 32768 * 10 ** (db / 20), int(48000 * sek)
with tempfile.TemporaryDirectory() as o:
    d = array.array("h")
    for i in range(n):
        v = round(amp * min(1, i / 2400, (n - i) / 2400) * math.sin(2 * math.pi * hz * i / 48000)); d.extend((v, v))
    open(o + "/ton.raw", "wb").write(d.tobytes())
    for q, t in ((o + "/ton.raw", "/kit/ton.raw"), (hier + "/ton.sh", "/kit/ton.sh")):
        r = subprocess.run([hier + "/schub.sh", q, t], capture_output=True, text=True); os.remove(q + ".gz")
        if "Treffer" not in r.stdout: sys.exit("Übertragung fehlgeschlagen: " + r.stdout)
    p = size(); print(f"Ton {hz:.0f} Hz, {db:.0f} dBFS, {sek:.1f} s, Verstärker {'gpio_129 low' if trocken else 'AN'}", flush=True)
    send(f"(sleep 1; /kit/ton.sh /kit/ton.raw {'trocken' if trocken else ''} > /tmp/ton.log 2>&1) &")
    subprocess.run([sys.executable, hier + "/roh.py", "4000", o], check=True, stdout=subprocess.DEVNULL)
    p = size(); send("cat /tmp/ton.log; echo ENDE''TON"); wait(p, "^ENDETON", 10)
    print("\n".join(l for l in since(p).splitlines() if l.startswith("Verst")))
    w = wave.open(o + "/mikros.wav"); ch = w.getnchannels(); a = array.array("h", w.readframes(10 ** 8))
B = 800	# 50 ms
win = [(.5 - .5 * math.cos(2 * math.pi * i / B)) * cmath.exp(-2j * math.pi * hz * i / 16000) * 4 / B for i in range(B)]
for c in range(ch):
    k = a[c::ch]; e = [abs(sum(map(lambda x, y: x * y, k[b:b + B], win))) for b in range(0, len(k) - B + 1, B)]
    r = sorted(e)[len(e) // 4]; m = max(e); dauer = .05 * sum(v > max(4 * r, m / 2) for v in e)
    print(f"Mikrofon {c}: Ruhe {r:6.2f}  Ton {m:8.1f}  ({20 * math.log10(max(m, .01) / max(r, .01)):5.1f} dB, {dauer:.2f} s lang)")
