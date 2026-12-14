#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# update-wlan.sh <adresse> [rootfs.tar.gz]: neues Image über SSH in den freien Slot, Neustart, warten bis der Slot "good" ist.
# Braucht am Echo den Schalter SSH und einen hinterlegten Schlüssel (docs/install-doppler.md in techo5-dot). Kernel, Initrd und
# U-Boot in /data/boot gibt es nur einmal: dieses Skript fasst sie nicht an.
# KEY=<schlüssel>, PORT=<port>, NUR_PRUEFEN=1 (nur Zustand zeigen), SSHOPT (weitere Optionen für ssh)
set -eo pipefail
cd "$(dirname "$0")/.."
H=${1:?Adresse fehlt}; F=${2:-techo5/techo5-dot/build/techo5-doppler-rootfs.tar.gz}
S() { ssh -i "${KEY:-$HOME/.ssh/id_ed25519}" -p "${PORT:-22}" $SSHOPT -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=8 -o ServerAliveInterval=5 \
	-o ServerAliveCountMax=3 "root@$H" "PATH=/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin; $1"; }
Z=/data/techo5-linux/update.tar.gz

S 'grep -q techo5.disk=main-A /proc/cmdline || { echo "nicht von der eMMC gestartet"; exit 1; }; slotctl status; df -h /data | tail -1'
alt=$(S 'cat /run/techo5/slot'); case $alt in a) neu=b ;; b) neu=a ;; *) echo "Slot unklar"; exit 1 ;; esac
[ "$(S "cat /store/techo5/slots/$alt.state")" = good ] || { echo "Slot $alt ist noch nicht good: erst abwarten"; exit 1; }
[ -z "$NUR_PRUEFEN" ] || exit 0

gzip -t "$F"; sum=$(shasum -a 256 "$F" | cut -c 1-64)
echo "== senden ($(($(wc -c < "$F") / 1048576)) MB)"; S "cat > $Z" < "$F"
[ "$(S "sha256sum $Z" | cut -c 1-64)" = "$sum" ] || { S "rm -f $Z"; echo "unvollständig angekommen"; exit 1; }
echo "== nach Slot $neu"; S "echo $alt > /store/techo5/active; slotctl install $Z; r=\$?; rm -f $Z; sync; exit \$r"
bid=$(S 'cat /proc/sys/kernel/random/boot_id')
echo "== Neustart"; S 'echo update > /data/techo5-linux/restart-reason; sync; reboot' || true
for i in $(seq 60); do
	sleep 5; r=$(S 'echo $(cat /proc/sys/kernel/random/boot_id) $(cat /run/techo5/slot) $(cat /store/techo5/slots/$(cat /run/techo5/slot).state)' 2>/dev/null) || continue
	read -r b s z <<< "$r"; [ "$b" != "$bid" ] || continue
	[ "$z" = good ] || { echo "   $((i * 5)) s: Slot $s: $z"; continue; }
	[ "$s" = $neu ] || { echo "Slot $neu kam nicht hoch, der Echo läuft wieder mit $s"; exit 1; }
	echo "== Slot $s ist good"; S 'slotctl status'; exit 0
done
echo "nach 5 Minuten nicht good oder nicht erreichbar; scheitert der neue Slot zweimal, startet der Echo von selbst wieder mit $alt"; exit 1
