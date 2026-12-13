#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""klatschtest.py: 4 s Rohaufnahme, dabei zwei- bis dreimal klatschen. Zeigt den Pegel über 300 Hz je 0,1 s und ob etwas zu hören war.
Die Aufnahme liegt nur im RAM des Echo und in einem temporären Ordner am Mac und wird danach gelöscht."""
import array, math, os, subprocess, sys, tempfile, wave
from statistics import median

hier = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(hier, ".."))
from sende import send

input("Enter drücken, dann sofort 4 Sekunden lang ein paar Mal klatschen ... ")
with tempfile.TemporaryDirectory() as o:
    print("Aufnahme läuft, klatschen! Danach dauert die Übertragung bis zu 2 Minuten.", flush=True)
    subprocess.run([sys.executable, os.path.join(hier, "roh.py"), "4000", o], check=True, stdout=subprocess.DEVNULL)
    w = wave.open(os.path.join(o, "mikros.wav")); ch = w.getnchannels(); a = array.array("h", w.readframes(10 ** 8))
send("chroot /stock /bin/sh -c 'rm -f /tmp/rawCapture*'")
a = a[:len(a) // ch * ch]; al = 1 / (1 + 2 * math.pi * 300 / 16000); P = []
for c in range(ch):
    d = a[c::ch]; y = y2 = x1 = u1 = 0.0; h = []
    for x in d:	# zweimal Hochpass 300 Hz gegen den 90-Hz-Grundton
        u = al * (y + x - x1); x1 = x; y = u; v = al * (y2 + u - u1); u1 = u; y2 = v; h.append(v)
    P.append([math.sqrt(sum(v * v for v in h[i:i + 1600]) / 1600) for i in range(1600, len(h) - 1599, 1600)])
gut = 0
for c, p in enumerate(P):
    r, m = median(p), max(p); gut += m > 8 * max(r, 1)
    print(f"Mikrofon {c}: Ruhe {r:6.1f}  Spitze {m:8.1f}  {'GEHÖRT' if m > 8 * max(r, 1) else '-'}")
print("Verlauf Mikrofon 6:", " ".join(f"{v:.0f}" for v in P[-1]))
print(f"Ergebnis: {gut} von {ch} Mikrofonen haben das Klatschen gehört")
