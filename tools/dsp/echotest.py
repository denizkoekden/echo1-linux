#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""echotest.py [dBFS] [mit]: Echounterdrückung des DSP. Der Echo spielt 9 s Rauschen, die letzten 4 s werden aufgenommen.
Vergleich Mikrofone roh gegen DSP-Ausgang je Band. Mit "mit" spielt zusätzlich der Bose die Tonleiter (stellt den Sprecher im Raum dar)."""
import array, os, subprocess, sys, tempfile, time, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [hier, os.path.join(hier, "..")]
from sende import send
from rauschen import rauschen
from tontest import leiter, auswerten
from spektren import baender

z = [x for x in sys.argv[1:] if x != "mit"]; db = float(z[0]) if z else -30; mit = "mit" in sys.argv
if not -60 <= db <= -15: sys.exit("Pegel -60 bis -15 dBFS")
with tempfile.TemporaryDirectory() as o:
    erg = {}
    for lauf in ("ruhe", "rauschen"):
        if lauf == "rauschen":
            q = o + "/t.raw"; open(q, "wb").write(rauschen(9, db).tobytes())
            r = subprocess.run([hier + "/schub.sh", q, "/kit/t.raw"], capture_output=True, text=True)
            if "-- Treffer" not in r.stdout: sys.exit("Übertragung: " + r.stdout)
            send("(/kit/ton.sh /kit/t.raw > /tmp/ton.log 2>&1) &"); time.sleep(4.5)
        if mit:
            t = o + "/b.wav"; w = wave.open(t, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(leiter(48000, 8).tobytes()); w.close()
            bose = subprocess.Popen([hier + "/../../build/out/mac/abspielen", "Bose", t, "0.4"], stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, hier + "/roh.py", "4000", o, "Mics,Processed"], check=True, stdout=subprocess.DEVNULL)
        if mit: bose.wait()
        for n in ("mikros", "processed"):
            w = wave.open(f"{o}/{n}.wav"); ch = w.getnchannels(); a = array.array("h", w.readframes(10 ** 8)); erg[lauf, n] = baender(a[(3 if ch > 3 else 0)::ch], 16000)
            if n == "mikros": print(f"{lauf}: größter Wert je Mikrofon", [max(map(abs, a[c::ch])) for c in range(ch)])
            if mit and n == "processed": print("DSP-Ausgang,", lauf); auswerten(a[0::ch], 1)
print("Band in Hz        Mikro 3 Ruhe  Mikro 3 Rauschen   DSP Ruhe  DSP Rauschen   Unterdrückung gegen Mikro 3")
for k in erg["ruhe", "mikros"]:
    v = [erg[l, n][k] for n in ("mikros", "processed") for l in ("ruhe", "rauschen")]
    print(f"{k[0]:5d}-{k[1]:5d}   {v[0]:13.1f} {v[1]:17.1f} {v[2]:10.1f} {v[3]:13.1f} {v[1] - v[3]:14.1f} dB")
