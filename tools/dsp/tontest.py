#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""tontest.py [lautstärke 0..1] [ordner]: Tonleiter auf dem Bluetooth-Lautsprecher abspielen, dabei 4 s alle 7 Mikrofone aufnehmen.
Jeder Ton dauert 0,5 s. Geprüft wird je Mikrofon: Pegel mit Ton gegen Pegel ohne Ton, Reihenfolge der Töne, Laufzeit gegen Mikrofon 0.
--synth prüft die Auswertung mit künstlichen Daten, ohne Ton und ohne Gerät."""
import array, cmath, math, os, subprocess, sys, tempfile, time, wave

HZ = [320, 512, 800, 1248, 2000, 3152, 5008]	# Vielfache von 16 Hz: ganze Perioden je Block
FS, BL, TON = 16000, 1000, 8000	# Blöcke von 62,5 ms, Ton 0,5 s
hier = os.path.dirname(os.path.abspath(__file__)); GERAET = "Bose"


def leiter(fs, sek):
    d = array.array("h"); n = fs // 2
    for k in range(int(sek * 2)):
        f = HZ[k % len(HZ)]
        for i in range(n):
            r = min(1, i / (fs * .01), (n - i) / (fs * .01))
            d.append(int(10000 * r * math.sin(2 * math.pi * f * i / fs)))
    return d


def auswerten(a, ch):
    n = len(a) // ch // BL; win = [.5 - .5 * math.cos(2 * math.pi * i / BL) for i in range(BL)]
    dreh = [[win[i] * cmath.exp(-2j * math.pi * f * i / FS) for i in range(BL)] for f in HZ]
    X = []	# X[kanal][ton][block]
    for c in range(ch):
        d = a[c::ch]
        X.append([[sum(map(lambda x, y: x * y, d[b * BL:(b + 1) * BL], w)) * 2 / (BL * .5) for b in range(n)] for w in dreh])
    # Tonfolge aus der Summe aller Mikrofone, ohne Wissen über den Startzeitpunkt
    # (je Ton auf seinen Ruhepegel bezogen, sonst gewinnt tieffrequentes Raumrauschen gegen leise hohe Töne)
    E = [[sum(abs(X[c][t][b]) ** 2 for c in range(ch)) for b in range(n)] for t in range(len(HZ))]
    ruhe = [sorted(e)[n // 2] + 0.05 for e in E]
    laut = [max(range(len(HZ)), key=lambda t: E[t][b] / ruhe[t]) for b in range(n)]
    folge = [laut[0]]
    for b in range(1, n):
        if laut[b] != folge[-1] and (b + 1 == n or laut[b + 1] == laut[b]): folge.append(laut[b])
    ok = all((y - x) % len(HZ) == 1 for x, y in zip(folge, folge[1:])) and len(folge) >= len(HZ)
    print("Gehörte Folge:", " ".join(str(HZ[t]) for t in folge), "->", "stimmt mit dem Testton überein" if ok else "passt NICHT")
    print("Pegel mit Ton / ohne Ton in dB je Mikrofon, darunter Laufzeit gegen Mikrofon 0 in µs (mehr = später)")
    print("Hz      " + "".join(f"     M{c}" for c in range(ch)))
    gut = [0] * ch
    for t, f in enumerate(HZ):
        an = [b for b in range(1, n - 1) if laut[b - 1] == laut[b] == laut[b + 1] == t]
        weg = [b for b in range(1, n - 1) if t not in laut[b - 1:b + 2]]
        if not an or not weg: print(f"{f:5d}   nicht in der Aufnahme"); continue
        z1, z2 = f"{f:5d}   ", "        "
        for c in range(ch):
            p = sum(abs(X[c][t][b]) ** 2 for b in an) / len(an); q = sum(abs(X[c][t][b]) ** 2 for b in weg) / len(weg)
            db = 10 * math.log10(max(p, 1e-9) / max(q, 1e-9)); gut[c] += db > 10; z1 += f" {db:6.1f}"
            k = sum(X[c][t][b] * X[0][t][b].conjugate() for b in an); z2 += f" {-cmath.phase(k) / 2 / math.pi / f * 1e6:6.0f}"
        print(z1); print(z2)
    for c in range(ch): print(f"Mikrofon {c}: {gut[c]} von {len(HZ)} Tönen mindestens 10 dB über Ruhe")


if __name__ == "__main__":
    if "--synth" in sys.argv:
        m = leiter(FS, 8)[2700:2700 + 64000]
        a = array.array("h", [int((m[i - c] if i >= c else 0) * .05 + 100 * math.sin(2 * math.pi * 90 * i / FS)) for i in range(64000) for c in range(7)])
        auswerten(a, 7); sys.exit()
    laut = sys.argv[1] if len(sys.argv) > 1 else "0.5"
    spieler = os.path.join(hier, "../../build/out/mac/abspielen")
    subprocess.run([spieler, GERAET, "-"], check=True)
    with tempfile.TemporaryDirectory() as o:
        o2 = sys.argv[2] if len(sys.argv) > 2 else o
        t = os.path.join(o, "ton.wav"); w = wave.open(t, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes(leiter(48000, 14).tobytes()); w.close()
        p = subprocess.Popen([spieler, GERAET, t, laut]); time.sleep(3)
        subprocess.run([sys.executable, os.path.join(hier, "roh.py"), "4000", o2], check=True, stdout=subprocess.DEVNULL)
        if p.wait(): sys.exit("Wiedergabe fehlgeschlagen")
        w = wave.open(os.path.join(o2, "mikros.wav")); auswerten(array.array("h", w.readframes(10 ** 8)), w.getnchannels())
