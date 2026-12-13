#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""wlan-einrichten.py [datei] [--name NETZ]: WLAN-Zugang für den Echo eingeben (am Mac, verdeckt) oder aus einer Datei lesen. Das Passwort wird zum WPA2-Schlüssel umgerechnet und nur dieser per
serieller Konsole auf den Echo übertragen (TECHO5-Image: /data/techo5-linux/wifi.conf auf der SD-Karte, sonst /kit/wpa.conf im RAM). Er steht weder im Log noch dauerhaft auf dem Mac. Braucht die laufende Konsole."""
import getpass, hashlib, os, re, sys, tempfile
from sende import send, since, size, wait

name = None
if "--name" in sys.argv:  # ersetzt den Namen aus der Datei
    i = sys.argv.index("--name")
    name = sys.argv[i + 1]
    del sys.argv[i:i + 2]
if len(sys.argv) > 1:  # Datei mit Zeilen SSID=... und Password=...
    d = dict(l.split("=", 1) for l in open(os.path.expanduser(sys.argv[1]), encoding="utf-8-sig").read().splitlines() if "=" in l)
    d = {k.strip().lower(): v for k, v in d.items()}
    if name:
        d["ssid"] = name
    if not {"ssid", "password"} <= d.keys():
        sys.exit("In der Datei fehlt SSID= oder Password=.")
    ssid, pw = d["ssid"].encode(), d["password"].encode()
else:
    ssid = (name or input("WLAN-Name: ")).encode()
    pw = getpass.getpass("Passwort (bleibt unsichtbar): ").encode()
if not 1 <= len(ssid) <= 32 or not 8 <= len(pw) <= 63:
    sys.exit("Name oder Passwort hat eine ungültige Länge.")
psk = hashlib.pbkdf2_hmac("sha1", pw, ssid, 4096, 32).hex()
p = size()
send("[ -d /data/techo5-linux ] && echo ORT''=image || echo ORT''=kit")
if not wait(p, r"^ORT=(image|kit)", 15):
    sys.exit("Der Echo antwortet nicht. Läuft die Konsole?")
image = "ORT=image" in since(p)
if image:  # Ist das Netz überhaupt zu sehen?
    p = size()
    send("pidof wpa_supplicant >/dev/null && { wpa_cli -p /run/wpa -i wlan0 scan >/dev/null; sleep 6; wpa_cli -p /run/wpa -i wlan0 scan_results | awk -F'\\t' 'NR>1{print \"NETZ|\" $5}'; }; echo SUCHE''=1")
    wait(p, r"^SUCHE=1", 20)
    netze = {l[5:] for l in since(p).splitlines() if l.startswith("NETZ|") and l[5:]}
    if netze and ssid.decode(errors="replace") not in netze:
        kern = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
        nah = [n for n in netze if kern(n) == kern(ssid.decode(errors="replace"))]
        sys.exit(f"Der Echo sieht kein Netz '{ssid.decode(errors='replace')}'." + (f" Gemeint ist wohl: --name '{nah[0]}'" if nah else ""))
if image:  # Format von wifi-set
    ziel, conf = "/data/techo5-linux/wifi.conf", f"ssid={ssid.hex()}\npsk={psk}\n"
    send("rx() { /usr/lib/techo5/doppler/busybox rx \"$@\"; }")  # fehlt im Image-busybox
else:
    ziel = "/kit/wpa.conf"
    conf = ("ctrl_interface=/run/wpa\ncountry=DE\nnetwork={\n"
            f"\tssid={ssid.hex()}\n\tscan_ssid=1\n\tkey_mgmt=WPA-PSK\n\tproto=RSN\n\tpsk={psk}\n}}\n")
fd, tmp = tempfile.mkstemp()  # Rechte 0600
try:
    os.write(fd, conf.encode())
    os.close(fd)
    send("umask 077")
    p = size()
    send(f"!put {tmp} {ziel} 115200")
    ok = wait(p, r"\[put\] (OK|FEHLER)", 90) and "[put] OK" in since(p)
finally:
    os.remove(tmp)
send(f"chmod 600 {ziel}; umask 022")
if not ok:
    sys.exit("Fehlgeschlagen. Läuft die Konsole und ist der Echo am Prompt?")
print("Übertragen.")
if image:
    print("Verbinde, das dauert bis zu einer Minute ...")
    p = size()
    send("techo5-net restart")
    wait(p, r"techo5-net: (address \d|not associated|associated but no lease|no )", 90)
    o = since(p)
    print("WLAN steht." if "techo5-net: address " in o else "Keine Verbindung: " + "; ".join(l for l in o.splitlines() if l.startswith("techo5-net: ") and "ipv6" not in l))
