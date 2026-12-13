#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# wachhalten.sh [Namensteil]: Bluetooth-Lautsprecher wach halten, jede Minute 1 s sehr leiser Ton (440 Hz, -40 dBFS)
d=$(mktemp -d); trap 'rm -r "${d:?}"' EXIT
python3 - "$d/w.wav" <<'P'
import math, struct, sys, wave
w = wave.open(sys.argv[1], "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
h = lambda i: min(1, i / 4800, (48000 - i) / 4800)
ton = b"".join(struct.pack("<h", int(327 * h(i) * math.sin(2 * math.pi * 440 * i / 48000))) for i in range(48000))
w.writeframes((ton + bytes(2 * 48000 * 59)) * 10)
P
swiftc -o "$d/ab" "$(dirname "$0")/abspielen.swift" 2>/dev/null || exit 1
while "$d/ab" "${1:-bose}" "$d/w.wav" 1; do :; done
echo "Ausgabegerät weg"
