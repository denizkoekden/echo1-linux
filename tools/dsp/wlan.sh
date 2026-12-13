#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# wlan.sh an|stand: nach tools/wlan-einrichten.py am WLAN anmelden, IP holen, Uhr stellen. Zeigt weder Namen noch Schlüssel
case $1 in
an)
	[ -s /kit/wpa.conf ] || { echo "kein Zugang: am Mac tools/wlan-einrichten.py"; exit 1; }
	[ -e /sys/class/net/wlan0 ] || { insmod /kit/ath6kl_core.ko; insmod /kit/ath6kl_sdio.ko; sleep 4; }
	mkdir -p /run/wpa /usr/bin /usr/share/udhcpc; ln -sf /kit/wpa_cli /usr/bin/wpa_cli
	cat > /usr/share/udhcpc/default.script <<'S'
#!/bin/sh
case $1 in
deconfig) ip addr flush dev $interface; ip link set $interface up ;;
bound|renew) ip addr flush dev $interface; ip addr add $ip/$mask dev $interface; [ -n "$router" ] && ip route replace default via ${router%% *}
	: > /etc/resolv.conf; for d in $dns; do echo "nameserver $d" >> /etc/resolv.conf; done ;;
esac
S
	chmod 755 /usr/share/udhcpc/default.script
	pidof wpa_supplicant >/dev/null || /kit/wpa_supplicant -B -i wlan0 -c /kit/wpa.conf -D nl80211 >/tmp/wpa.log 2>&1
	i=0; while [ $i -lt 30 ] && ! wpa_cli -p /run/wpa -i wlan0 status | grep -q wpa_state=COMPLETED; do sleep 1; i=$((i+1)); done
	pidof udhcpc >/dev/null || udhcpc -i wlan0 -b -t 10 >/tmp/udhcpc.log 2>&1
	ntpd -n -q -p pool.ntp.org >/dev/null 2>&1; ;;
esac
wpa_cli -p /run/wpa -i wlan0 status 2>/dev/null | grep -E '^(wpa_state|key_mgmt|freq|wifi_generation)='
wpa_cli -p /run/wpa -i wlan0 signal_poll 2>/dev/null | grep -E 'RSSI|LINKSPEED|WIDTH'
ip addr show wlan0 | grep -q 'inet ' && echo "IP: ja" || echo "IP: nein"; date
