#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Serielle Konsole starten (im Hintergrund laufen lassen); nur eine Instanz pro Port
cd "$(dirname "$0")/.." || exit 1
P=${1:-$(ls /dev/cu.usbserial-* 2>/dev/null | head -1)}; [ -n "$P" ] || { echo "kein Adapter"; exit 1; }
L="$PWD/logs/fern-$(date +%Y%m%d-%H%M%S).log"
: >> "$L"; printf '%s\n' "$L" > logs/.aktuell; : > logs/.befehle
exec python3 tools/console.py "$P" "$L" logs/.befehle
