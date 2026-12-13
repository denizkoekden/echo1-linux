#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""phase.py mikros.wav [hz ...]: Phase und Pegel der 7 Mikrofone bei einzelnen Frequenzen, dazu Ebenenwellen-Fit.
Schall läuft am Ring (Mitte + 6 außen) als Kosinus der Richtung auf, elektrisches Brummen hat überall 0 oder 180 Grad."""
import array, cmath, math, sys, wave
w = wave.open(sys.argv[1]); ch, fs = w.getnchannels(), w.getframerate()
a = array.array("h", w.readframes(10 ** 8)); n = len(a) // ch; a = a[:n * ch]
N = 4096
def spek(c, f):
    win = [(.5 - .5 * math.cos(2 * math.pi * i / N)) * cmath.exp(-2j * math.pi * f * i / fs) for i in range(N)]
    d = a[c::ch]
    return [sum(d[s + i] * win[i] for i in range(N)) for s in range(0, n - N + 1, N // 2)]
for f in [float(x) for x in sys.argv[2:]] or [90, 531]:
    X = [spek(c, f) for c in range(ch)]
    P = [sum(abs(v) ** 2 for v in x) for x in X]
    print(f"{f:.0f} Hz:")
    for c in range(ch):
        k = sum(v * u.conjugate() for v, u in zip(X[c], X[0])); koh = abs(k) ** 2 / (P[c] * P[0])
        print(f"  Kanal {c}: {10 * math.log10(P[c] / P[0]):6.1f} dB  Phase {math.degrees(cmath.phase(k)):7.1f} Grad  ({-cmath.phase(k) / 2 / math.pi / f * 1e6:7.0f} us)  Kohärenz {koh:.2f}")
