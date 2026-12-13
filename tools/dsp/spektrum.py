#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""spektrum.py datei.wav: je Kanal Effektivwert, Anteil über 300 Hz, stärkste Linien und Ähnlichkeit zu Kanal 0."""
import array, cmath, math, sys, wave

def fft(x):
    n = len(x)
    if n == 1: return x
    e, o = fft(x[::2]), fft(x[1::2]); t = [cmath.exp(-2j * math.pi * k / n) * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]

w = wave.open(sys.argv[1]); ch, fs = w.getnchannels(), w.getframerate()
a = array.array("h", w.readframes(10 ** 8)); a = a[:len(a) // ch * ch]; N = 8192
print(f"{ch} Kanäle, {fs} Hz, {len(a) // ch / fs:.2f} s"); ref = None
for c in range(ch):
    d = a[c::ch]; m = sum(d) / len(d); P = [0] * (N // 2)
    for s in range(0, len(d) - N + 1, N // 2):
        X = fft([(d[s + i] - m) * (.5 - .5 * math.cos(2 * math.pi * i / N)) for i in range(N)])
        for k in range(N // 2): P[k] += abs(X[k]) ** 2
    S = sum(P) or 1; hoch = sum(P[int(300 * N / fs):]); rms = math.sqrt(sum((x - m) ** 2 for x in d) / len(d))
    if ref is None: ref = [x - m for x in d]
    q = math.sqrt(sum(x * x for x in ref) * sum((x - m) ** 2 for x in d)) or 1
    k = sum(x * (y - m) for x, y in zip(ref, d)) / q
    top = []
    for i in sorted(range(2, N // 2 - 1), key=lambda i: -P[i]):
        if all(abs(i - j) > 4 for j in top): top.append(i)
        if len(top) == 5: break
    print(f"Kanal {c}: Mittel {m:7.1f}  Effektiv {rms:7.1f}  >300 Hz {rms * math.sqrt(hoch / S):6.1f}  Ähnlichkeit K0 {k:5.2f}  Linien " +
          ", ".join(f"{i * fs / N:.0f} Hz ({100 * sum(P[i - 2:i + 3]) / S:.0f}%)" for i in top))
