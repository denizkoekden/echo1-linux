#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""sende.py <timeout> <regex> [zeilen...]: Zeilen über die laufende Konsole senden, auf Muster warten, Ausgabe zeigen."""
import os, re, sys, time

LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
LOG = open(os.path.join(LOGS, ".aktuell")).read().strip()


def size():
    return os.path.getsize(LOG)


def since(pos):
    with open(LOG, "rb") as f:
        f.seek(pos)
        return re.sub(rb"\x1b\[[0-9;]*[a-zA-Z]|[^\t\n -~]", b"", f.read()).decode()


def send(*lines):
    with open(os.path.join(LOGS, ".befehle"), "a") as f:
        f.write("".join(l + "\n" for l in lines))


def wait(pos, pattern, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if re.search(pattern, since(pos), re.M):
            time.sleep(1.5)
            return True
        time.sleep(0.2)
    return False


if __name__ == "__main__":
    p = size()
    send(*sys.argv[3:])
    hit = wait(p, sys.argv[2], float(sys.argv[1]))
    o = since(p)
    print(o if len(o) < 6000 else o[:1500] + "\n[...]\n" + o[-4400:])
    print("--", "Treffer" if hit else "ZEITLIMIT")
    sys.exit(not hit)
