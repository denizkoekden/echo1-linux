#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""frequenzgang.py <dBFS> <links|rechts|beide>[-aus] ...: Stufentöne über den Echo-Lautsprecher, Pegel an den eigenen Mikrofonen.
-aus lässt gpio_129 auf low. Werte in dB (Effektivwert über alle 7 Mikrofone, 0 dB = 1 Digit), K = Klirrfaktor aus 2. und 3. Oberwelle."""
import array, cmath, math, os, subprocess, sys, tempfile, time, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(hier, ".."))
from sende import send, since, size, wait

HZ = [64, 96, 128, 200, 304, 504, 800, 1248, 2000, 3152, 5008, 7000]; N = 1000	# Fenster 62,5 ms, Ton 0,25 s
db = float(sys.argv[1]); amp = 32768 * 10 ** (db / 20)
if not -60 <= db <= -10: sys.exit("Pegel -60 bis -10 dBFS")
win = [(.5 - .5 * math.cos(2 * math.pi * i / N)) * 4 / N for i in range(N)]


def G(k, b, f):
    return abs(sum(map(lambda x, w: x * w, k[b:b + N], [w * cmath.exp(-2j * math.pi * f * i / 16000) for i, w in enumerate(win)])))


erg = {}
for v in sys.argv[2:]:
    seite, aus = v.split("-")[0], v.endswith("-aus"); d = array.array("h")
    for f in HZ:
        for i in range(12000):
            x = round(amp * min(1, i / 960, (12000 - i) / 960) * math.sin(2 * math.pi * f * i / 48000))
            d.extend((x if seite != "rechts" else 0, x if seite != "links" else 0))
    with tempfile.TemporaryDirectory() as o:
        q = o + "/t.raw"; open(q, "wb").write(d.tobytes())
        r = subprocess.run([hier + "/schub.sh", q, "/kit/t.raw"], capture_output=True, text=True)
        if "-- Treffer" not in r.stdout: sys.exit("Übertragung: " + r.stdout)
        p = size(); send(f"(sleep 1; /kit/ton.sh /kit/t.raw {'trocken' if aus else ''} > /tmp/ton.log 2>&1) &"); time.sleep(.6)
        subprocess.run([sys.executable, hier + "/roh.py", "4000", o], check=True, stdout=subprocess.DEVNULL)
        w = wave.open(o + "/mikros.wav"); ch = w.getnchannels(); a = array.array("h", w.readframes(10 ** 8))
    K = [a[c::ch] for c in range(ch)]; L = len(K[0]); Z = []
    # Beginn der Tonfolge suchen: Lage mit der größten Summe über die Töne ab 504 Hz
    P = {f: [G(K[3], b, f) for b in range(0, L - N, N // 2)] for f in HZ[5:]}
    M = {f: sorted(x)[len(x) // 2] + .5 for f, x in P.items()}	# Ruhepegel je Ton
    t = lambda s, j: s + 8 * (5 + j) + 3
    s0 = max(range(-16, len(P[504])), key=lambda s: sum(math.log(max(P[f][t(s, j)] / M[f], 1)) if 0 <= t(s, j) < len(P[f]) else 0 for j, f in enumerate(HZ[5:])))
    for j, f in enumerate(HZ):
        b = (s0 + 8 * j + 3) * (N // 2)
        if b < 0 or b + N > L: Z.append((None, None)); continue
        e = lambda g: math.sqrt(sum(G(k, b, g) ** 2 for k in K) / ch)
        g = e(f); h = math.sqrt(sum(e(m * f) ** 2 for m in (2, 3) if m * f < 8000)); Z.append((20 * math.log10(max(g, .01)), 100 * h / max(g, .01)))
    erg[v] = Z; print("fertig:", v, "Start", s0 * N / 32000, "s", flush=True)
print("Hz     " + "".join(f"{v:>18}" for v in erg))
for j, f in enumerate(HZ):
    print(f"{f:5d}  " + "".join("                 -" if erg[v][j][0] is None else f"{erg[v][j][0]:8.1f} K{erg[v][j][1]:6.1f}% " for v in erg))
