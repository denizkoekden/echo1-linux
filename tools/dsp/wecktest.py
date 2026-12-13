#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""wecktest.py [lautstärke] [--gegen]: spricht mit Mac-Stimmen das Weckwort (oder Gegenproben) über die Bose und zählt die Wörter,
die echod auf dem Echo erkennt. Braucht laufende Konsole und /kit/techo5.sh an. Nimmt nichts auf."""
import os, re, subprocess, sys, tempfile, time
t = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, t + "/..")
from sende import send, since, size, wait
STIMMEN = ["Samantha", "Daniel", "Anna", "Reed (Englisch (USA))", "Sandy (Deutsch (Deutschland))", "Rocko (Englisch (UK))", "Shelley (Englisch (USA))", "Eddy (Deutsch (Deutschland))"]
GEGEN = ["Guten Abend, wie war dein Tag heute?", "Der Regler steht auf siebzehn Grad.", "I left the kettle on the table.", "Alexander fährt morgen nach Texas."]
laut = next((a for a in sys.argv[1:] if a[0] != "-"), "0.3"); gegen = "--gegen" in sys.argv
def zeilen():
    p = size(); send("wc -l < $L; echo ENDE''W"); wait(p, "ENDEW", 15)
    return int(re.findall(r"^\s*(\d+)\s*$", since(p), re.M)[-1])
send("L=/data/techo5-linux/echod.log; [ -e $L ] || L=/tmp/echod.log"); time.sleep(1)
with tempfile.TemporaryDirectory() as o:
    for k, s in enumerate(STIMMEN):
        for n, satz in enumerate(GEGEN[k % 4:k % 4 + 1] if gegen else [os.environ.get("WORT", "Hey Jarvis")]):
            subprocess.run(["say", "-v", s, "-o", f"{o}/w.aiff", satz], check=True)
            a = zeilen(); subprocess.run([t + "/../../build/out/mac/abspielen", "Bose", f"{o}/w.aiff", laut], check=True, stdout=subprocess.DEVNULL); time.sleep(6)
            p = size(); send(f"tail -n +{a + 1} $L | cut -c1-200; echo ENDE''L"); wait(p, "ENDEL", 15)
            print(f"== {s}: {satz}"); print("\n".join(l for l in since(p).splitlines() if re.match(r"\S* ?[IWED] \[", l))); sys.stdout.flush()
