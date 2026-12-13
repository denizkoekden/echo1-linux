#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""aufnahme.py [sekunden] [ziel.wav]: die letzten Sekunden aus BMicsOut.shm (Strahl des DSP, 16 kHz mono) über die Konsole holen."""
import array, base64, gzip, math, os, re, sys, wave
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sende import send, since, size, wait
from logputz import putzen

sek = float(sys.argv[1]) if len(sys.argv) > 1 else 2
ziel = sys.argv[2] if len(sys.argv) > 2 else "aufnahme.wav"
n, ring, kopf = int(sek * 16000) // 64 * 64, 1048576, 0x70
p = size()
send(f"S=/dev/shm/BMicsOut.shm; P=$(hexdump -s 16 -n 4 -e '1/4 \"%u\"' $S); A=$(( (P - {n}) / 64 * 64 )); [ $A -lt 0 ] && A=0; "
     f"tail -c +$(({kopf} + 1 + A * 2)) $S | head -c {n * 2} | gzip -9 | base64; echo ENDE''B64")
if not wait(p, "^ENDEB64", 30 + sek * 10):
    sys.exit("Zeitlimit\n" + since(p)[-500:])
t = since(p); putzen()
z = [l for l in t.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]{4,76}", l) and l != "ENDEB64"]
d = array.array("h", gzip.decompress(base64.b64decode("".join(z))))
with wave.open(ziel, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(d.tobytes())
m = sum(d) / len(d)
print(f"{ziel}: {len(d)} Werte, min {min(d)}, max {max(d)}, Mittel {m:.1f}, Effektivwert {math.sqrt(sum((x - m) ** 2 for x in d) / len(d)):.1f}")
for i in range(0, len(d), 4000):
    b = d[i:i + 4000]; mm = sum(b) / len(b)
    print(f"  {i / 16000:5.2f} s  {math.sqrt(sum((x - mm) ** 2 for x in b) / len(b)):7.1f}")
