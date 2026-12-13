# SPDX-License-Identifier: GPL-2.0-only
"""spektren.py: gemeinsame Rechenhilfe, Leistung je Frequenzband in dB (0 dB = 1 Digit effektiv)."""
import cmath, math

BAND = [(60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 7500)]


def fft(x):
    n = len(x)
    if n == 1: return x
    e, o = fft(x[::2]), fft(x[1::2]); t = [cmath.exp(-2j * math.pi * k / n) * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]


def baender(d, fs, N=2048):
    w = [.5 - .5 * math.cos(2 * math.pi * i / N) for i in range(N)]; P = [0.0] * (N // 2); n = 0
    for s in range(0, len(d) - N + 1, N):
        n += 1
        for k, v in enumerate(fft([x * y for x, y in zip(d[s:s + N], w)])[:N // 2]): P[k] += abs(v) ** 2
    norm = 2 / (n * N * N * .375)
    return {b: 10 * math.log10(max(1e-6, norm * sum(P[int(b[0] * N / fs):int(b[1] * N / fs)]))) for b in BAND}
