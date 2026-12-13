#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""notstart.py [kernel] [initrd.cpio]: Echo nur über die serielle Leitung starten. Der Bootloader muss am Prompt stehen
(Konsole läuft, Strom ziehen und stecken). Startet den Slot auf main-A; fehlt er, bleibt das
Startsystem mit Root-Shell auf der Konsole stehen. Für die Karte: techo5/out/image/UIMAGE angeben. Dauert rund 13 min."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sende import send, size, since, wait
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "techo5/out/image")
kernel = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else O + "/UIMAGE-intern")
initrd = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else O + "/initrd.cpio")
p = size(); send("version")
if not wait(p, r"uboot > *$", 10): sys.exit("kein Bootloader-Prompt")
baud = 115200
send("mw.l 0x86000000 0 0x100000")
for f, a in ((kernel, "0x84000000"), (initrd, "0x86000000")):
    p = size(); print(f"{os.path.basename(f)}: {os.path.getsize(f)} Bytes, rund {os.path.getsize(f) * 11 // baud} s", flush=True)
    send(f"!lade {f} {a} {baud}")
    if not wait(p, r"\[lade\] (OK|FEHLER)", 1500) or "[lade] OK" not in since(p): sys.exit("Übertragung fehlgeschlagen")
send("mw.w 0x48002262 0x18; mw.l 0x6d00008c 0x20", "bootm 0x84000000")
