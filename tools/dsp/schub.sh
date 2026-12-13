#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# schub.sh <lokal> <ziel>: Datei gepackt ueber die Konsole auf den Echo schieben
cd "$(dirname "$0")/../.." || exit 1
t=$(mktemp -d); gzip -c "$1" > "$t/s.gz"
python3 tools/sende.py 160 '^\[put\] (OK|.*[Ff]ehl)' "!put $t/s.gz /tmp/s.gz" | grep '^\[put\] [OF]'
python3 tools/sende.py 20 '^SCHUBOK' "gunzip -c /tmp/s.gz > $2 && chmod 755 $2 && echo SCHUB''OK" | tail -1
rm -r "${t:?}"
