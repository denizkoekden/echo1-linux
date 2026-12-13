# SPDX-License-Identifier: GPL-2.0-only
# ath6kl: Broadcast-Deauth nicht an die Firmware geben. Sie baut darauf den eigenen AP ab, ohne Meldung an den Treiber:
# Der AP gilt als gestartet, sendet aber nichts. hostapd/wpa_supplicant schicken ihn bei jedem AP-Start (broadcast_deauth).
d='/src/linux-7.4-rc6/drivers/net/wireless/ath/ath6kl/'
s=open(d+'cfg80211.c').read()
if 'stops the BSS on a broadcast' not in s:
    o='''	const u8 *addr = params->mac ? params->mac : bcast_addr;

'''
    assert s.count(o)==1
    s=s.replace(o,'''	const u8 *addr = params->mac ? params->mac : bcast_addr;
	int i, ret = 0;

	/*
	 * The AR6004 firmware stops the BSS on a broadcast deauth, without
	 * telling the host: the AP looks started and sends nothing. hostapd
	 * sends one at every start. Deauthenticate the stations one by one.
	 */
	if (ar->target_type == TARGET_TYPE_AR6004 &&
	    is_broadcast_ether_addr(addr)) {
		for (i = 0; i < AP_MAX_NUM_STA; i++) {
			u8 mac[ETH_ALEN];

			if (!(ar->sta_list_index & BIT(i)))
				continue;
			ether_addr_copy(mac, ar->sta_list[i].mac);
			ret = ath6kl_wmi_ap_set_mlme(ar->wmi, vif->fw_vif_idx,
						     WMI_AP_DEAUTH, mac,
						     WLAN_REASON_PREV_AUTH_NOT_VALID);
			if (ret)
				break;
		}
		return ret;
	}

''')
    open(d+'cfg80211.c','w').write(s)

# Offenes Netz: wpa_supplicant/hostapd melden eine neue Station nur als "nicht freigegeben" (UNAUTHORIZE), nie als freigegeben.
# Die Firmware verwirft dann jedes direkt adressierte Datenpaket an sie, nur Rundsendungen kommen an.
if 'An open network has nothing to authorize' not in s:
    o='''	if (params->sta_flags_set & BIT(NL80211_STA_FLAG_AUTHORIZED))
		return ath6kl_wmi_ap_set_mlme('''
    assert s.count(o)==1
    s=s.replace(o,'''	/*
	 * An open network has nothing to authorize: hostapd clears the flag
	 * for a new station and never sets it, and the firmware then drops
	 * every unicast frame to that station.
	 */
	if (params->sta_flags_set & BIT(NL80211_STA_FLAG_AUTHORIZED) ||
	    (vif->auth_mode == NONE_AUTH && vif->prwise_crypto == NONE_CRYPT))
		return ath6kl_wmi_ap_set_mlme(''')
    open(d+'cfg80211.c','w').write(s)
