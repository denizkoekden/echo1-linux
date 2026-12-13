#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# algo.sh "<Schlüssel>" <wert> [...] : AlgoConfig in der RAM-Kopie von DSP.cfg ändern und die Kette neu starten. Ohne Werte: Amazons Vorgabe.
# KONSOLE=1: Meldungen von audioproxyd auf die Konsole statt ins Syslog (brauchen dsplast.py und echoverlauf.py)
Q=/mnt/b/usr/local/etc/audioproxyd/DSP.cfg; Z=/stock/usr/local/etc/audioproxyd/DSP.cfg
cat $Q > /tmp/dsp.cfg
while [ $# -ge 2 ]; do
	sed -i "1,/\"AlgoBTConfig\"/s/\(\"$1\" *: *\)[^,]*/\1$2/" /tmp/dsp.cfg; shift 2; done
cat /tmp/dsp.cfg > $Z; sed -n '2,15p' $Z | tr -d '\n\t '; echo
OHNEWD=1 sh /kit/lauf.sh 20 > /tmp/lauf.log 2>&1; [ -n "$KONSOLE" ] && { rm -f /dev/log; killall syslogd; }
grep -E "^DSP-Takt|^FEHLER|^DAC" /tmp/lauf.log; echo "audioproxyd $(pidof audioproxyd)"
grep -q " /mnt/b .* ro[, ]" /proc/mounts && echo "eMMC nur lesend"
