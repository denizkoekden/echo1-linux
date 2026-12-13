#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""sprachrunde.py [stimme] [lautstärke] [frage]: sagt über die Bose Weckwort plus Frage und zeigt, was echod daraus macht."""
import os, re, subprocess, sys, tempfile, time
t = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, t + "/..")
from sende import send, since, size, wait
a = sys.argv[1:] + [None] * 3
stimme, laut, frage = a[0] or "Anna", a[1] or "0.3", a[2] or "Wie spät ist es?"
wort = os.environ.get("WORT", "Hey Jarvis")  # nicht Alexa: im Haus stehen mehrere
LOG = "/data/techo5-linux/echod.log"
p = size(); send(f"wc -l < {LOG}; echo ENDE''W"); wait(p, "^ENDEW", 15)
n = int(re.findall(r"^\s*(\d+)\s*$", since(p), re.M)[-1])
with tempfile.TemporaryDirectory() as o:
    # Weckwort von einer englischen Stimme, die Frage von der deutschen
    subprocess.run(["say", "-v", os.environ.get("WECKSTIMME", "Samantha"), "-o", o + "/a.aiff", f"{wort} [[slnc 900]]"], check=True)
    subprocess.run(["say", "-v", stimme, "-o", o + "/b.aiff", frage], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", o + "/a.aiff", "-i", o + "/b.aiff", "-filter_complex",
                    "[0]aresample=22050[a];[1]aresample=22050[b];[a][b]concat=n=2:v=0:a=1", o + "/w.aiff"], check=True)
    subprocess.run([t + "/../../build/out/mac/abspielen", "Bose", o + "/w.aiff", laut], check=True, stdout=subprocess.DEVNULL)
time.sleep(14)
p = size(); send(f"tail -n +{n + 1} {LOG} | grep -vE 'Sync|sendspin|Metadata' | cut -c1-230; echo ENDE''L"); wait(p, "^ENDEL", 20)
print("\n".join(l for l in since(p).splitlines() if re.match(r"\S* ?[IWED] \[", l)))
