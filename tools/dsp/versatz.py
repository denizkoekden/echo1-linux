#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""versatz.py [ordner] [dBFS]: Rauschen auf dem Echo, 1,5 s Mikrofone + DSP-Ausgang + Referenz in EINER Aufnahme. Zeigt den Zeitversatz zur Referenz
und die Kohärenz (wie viel ein linearer Echofilter höchstens herausrechnen könnte)."""
import array, cmath, math, os, subprocess, sys, tempfile, time, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [hier, os.path.join(hier, "..")]


def fft(x, r=1):
    n = len(x)
    if n == 1: return x
    e, o = fft(x[::2], r), fft(x[1::2], r); t = [cmath.exp(-2j * r * math.pi * k / n) * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]


def lies(f):
    w = wave.open(f); ch = w.getnchannels(); a = array.array("h", w.readframes(10 ** 8)); return [a[c::ch] for c in range(ch)], w.getframerate()


def auswerten(o):
    mik, _ = lies(o + "/mikros.wav"); dsp, _ = lies(o + "/processed.wav"); ref, fs = lies(o + "/reference.wav")
    r = ref[0]; r = [sum(r[max(0, 3 * i - 2):3 * i + 3]) / 5 for i in range(len(r) // 3)]	# 48 -> 16 kHz, grober Tiefpass
    n = 16384; L = min(len(r), len(mik[0]), len(dsp[0])); print(f"Länge {L / 16000:.2f} s, Pegel Mikro 3 {20 * math.log10(math.sqrt(sum(x * x for x in mik[3]) / len(mik[3])) + .01):.1f} dB, DSP-Ausgang {20 * math.log10(math.sqrt(sum(x * x for x in dsp[0]) / len(dsp[0])) + .01):.1f} dB")
    R = fft([float(x) for x in r[:n]] + [0.0] * n)
    for name, s in [("Mikro 0", mik[0]), ("Mikro 3", mik[3]), ("Mikro 6", mik[6]), ("DSP", dsp[0])]:
        Y = fft([float(x) for x in s[:n]] + [0.0] * n); X = [y * x.conjugate() for x, y in zip(R, Y)]
        X = [x / (abs(x) + 1e-9) if 250 / 16000 * 2 * n < min(k, 2 * n - k) < 6000 / 16000 * 2 * n else 0 for k, x in enumerate(X)]
        z = [v.real for v in fft(X, -1)]; m = max(range(2 * n), key=lambda k: abs(z[k])); e = math.sqrt(sum(v * v for v in z) / len(z))
        lag = m if m < n else m - 2 * n
        print(f"{name}: Versatz {lag} Werte = {lag / 16:.2f} ms, Spitze {abs(z[m]) / e:.0f}-fach über Grund")
        # Kohärenz nach Ausgleich des Versatzes
        N = 2048; c = [[0, 0, 0] for _ in range(N // 2)]; w = [.5 - .5 * math.cos(2 * math.pi * i / N) for i in range(N)]
        for b in range(max(0, -lag), min(len(r), len(s) - lag) - N, N // 2):
            A = fft([x * y for x, y in zip(r[b:b + N], w)]); B = fft([x * y for x, y in zip(s[b + lag:b + lag + N], w)])
            for k in range(N // 2): c[k][0] += B[k] * A[k].conjugate(); c[k][1] += abs(A[k]) ** 2; c[k][2] += abs(B[k]) ** 2
        print("   Kohärenz:", " ".join(f"{lo}-{hi} Hz {sum(abs(c[k][0]) ** 2 / (c[k][1] * c[k][2] + 1e-9) for k in range(lo * N // 16000, hi * N // 16000)) / ((hi - lo) * N // 16000):.2f}" for lo, hi in [(120, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 7000)]))


if __name__ == "__main__":
    from sende import send
    from rauschen import rauschen
    with tempfile.TemporaryDirectory() as t:
        o = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else t; q = t + "/t.raw"; open(q, "wb").write(rauschen(9, float(sys.argv[2]) if len(sys.argv) > 2 else -30).tobytes())
        r = subprocess.run([hier + "/schub.sh", q, "/kit/t.raw"], capture_output=True, text=True)
        if "-- Treffer" not in r.stdout: sys.exit("Übertragung: " + r.stdout)
        send("(/kit/ton.sh /kit/t.raw > /tmp/ton.log 2>&1) &"); time.sleep(6)
        subprocess.run([sys.executable, hier + "/roh.py", "1500", o, "Mics,Processed,Reference"], check=True, stdout=subprocess.DEVNULL); auswerten(o)
