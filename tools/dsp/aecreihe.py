#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""aecreihe.py [dBFS]: Echounterdrückung mit verschiedenen Einträgen in DSP.cfg vergleichen (nur RAM-Kopie, siehe algo.sh).
Je Einstellung Neustart der Kette, 20 s Rauschen auf dem Echo, nach 14 s Aufnahme. Tabelle: Pegel am DSP-Ausgang gegen "AEC aus" in dB (negativ = leiser)."""
import array, math, os, re, subprocess, sys, tempfile, time, wave
hier = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [hier, os.path.join(hier, "..")]
from rauschen import rauschen
from sende import send, since, size, wait
from spektren import BAND, baender

REIHE = [("AEC aus", {"AEC Bypass": '"true"'}), ("Amazon", {}), ("Delay 600", {"AEC Delay": 600}), ("Delay 512", {"AEC Delay": 512}), ("Delay 704", {"AEC Delay": 704}),
         ("DTD aus", {"DTD Bypass": '"true"'}), ("DTD+EDD+EPCD aus", {k + " Bypass": '"true"' for k in ("DTD", "EDD", "EPCD")}), ("FBF+MBS aus", {k + " Bypass": '"true"' for k in ("FBF", "MBS")}),
         # FBF+MBS+AEC zusammen aus: Firmware meldet endlos "Out of bound5!", nicht verwenden
         ("RES an", {"RES Bypass": '"false"'}), ("RES+NR an", {"RES Bypass": '"false"', "NR Bypass": '"false"'}), ("Amazon", {})]


def lies(f, k):
    w = wave.open(f); c = w.getnchannels(); return array.array("h", w.readframes(10 ** 8))[k::c]


db = float(sys.argv[1]) if len(sys.argv) > 1 else -30
with tempfile.TemporaryDirectory() as o:
    q = o + "/t.raw"; open(q, "wb").write(rauschen(20, db).tobytes())
    if "-- Treffer" not in subprocess.run([hier + "/schub.sh", q, "/kit/t20.raw"], capture_output=True, text=True).stdout: sys.exit("Übertragung fehlgeschlagen")
    print("Einstellung".ljust(18), " ".join(f"{a}-{b}".rjust(9) for a, b in BAND), flush=True); null = None
    for name, d in REIHE:
        p = size(); send("sh /kit/algo.sh " + " ".join(f"'{k}' '{v}'" for k, v in d.items()) + "; echo ENDE''R"); wait(p, "ENDER", 90); t = since(p)
        if "Takt eingerastet" not in t or "FEHLER" in t: print(name, "START FEHLGESCHLAGEN", t[-300:]); continue
        time.sleep(3); send("(/kit/ton.sh /kit/t20.raw >/dev/null 2>&1) &"); time.sleep(14)
        r = subprocess.run([sys.executable, hier + "/roh.py", "2000", o, "Mics,Processed"], capture_output=True, text=True)
        if r.returncode: print(name, "Aufnahme fehlgeschlagen", r.stderr[-200:]); continue
        if len(lies(o + "/mikros.wav", 3)) < 16000: print(name, "Aufnahme leer", flush=True); continue
        m = list(baender(lies(o + "/mikros.wav", 3), 16000).values()); a = list(baender(lies(o + "/processed.wav", 0), 16000).values())
        if null is None: null = a; print("Mikro 3 (absolut)".ljust(18), " ".join(f"{x:9.1f}" for x in m)); print("AEC aus (absolut)".ljust(18), " ".join(f"{x:9.1f}" for x in a), flush=True); continue
        print(name.ljust(18), " ".join(f"{x - y:9.1f}" for x, y in zip(a, null)), flush=True)
