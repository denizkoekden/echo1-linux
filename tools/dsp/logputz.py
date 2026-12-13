#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""logputz.py: Audiodaten (Base64 aus roh.py und aufnahme.py) im aktuellen Konsolenlog mit Punkten überschreiben.
Gleiche Länge, darum stört es die laufende Konsole nicht. Wird von roh.py und aufnahme.py automatisch aufgerufen."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sende import LOG


def putzen():
    d = open(LOG, "rb").read(); n = 0
    with open(LOG, "r+b") as f:
        for m in re.finditer(rb"(?:ENDE''B64|rawCaptureVoip\.wav)[\r\n]+(.*?)(?=^ENDE(?:ROH|B64)|\Z)", d, re.S | re.M):
            for z in re.finditer(rb"^[A-Za-z0-9+/=]{4,76}(?=\r*$)", m[1], re.M):
                f.seek(m.start(1) + z.start()); f.write(b"." * len(z[0])); n += 1
    return n


if __name__ == "__main__":
    print(putzen(), "Zeilen überschrieben")
