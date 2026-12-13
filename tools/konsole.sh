#!/bin/bash
# Serielle Konsole starten (im Hintergrund laufen lassen); nur eine Instanz pro Port
cd "$(dirname "$0")/.." || exit 1
L="$PWD/logs/fern-$(date +%Y%m%d-%H%M%S).log"
: >> "$L"; printf '%s\n' "$L" > logs/.aktuell; : > logs/.befehle
exec python3 tools/console.py "${1:-/dev/cu.usbserial-A5069RR4}" "$L" logs/.befehle
