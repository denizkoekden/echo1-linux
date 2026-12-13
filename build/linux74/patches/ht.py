# SPDX-License-Identifier: GPL-2.0-only
# ath6kl: Modulparameter force_ht, 11n auch ohne RSN-CAP-OVERRIDE anbieten
d='/src/linux-7.4-rc6/drivers/net/wireless/ath/ath6kl/'
s=open(d+'cfg80211.c').read()
if 'force_ht' not in s:
    a='static unsigned int ath6kl_p2p;' ; 
    i=s.index('static const struct ieee80211_txrx_stypes') if 'static const struct ieee80211_txrx_stypes' in s else s.index('#define RATETAB_ENT')
    s=s[:i]+'static bool force_ht;\nmodule_param(force_ht, bool, 0444);\nMODULE_PARM_DESC(force_ht, "Offer 802.11n even if the firmware lacks RSN-CAP-OVERRIDE");\n\n'+s[i:]
    o='''	if (!(ht &&
	      test_bit(ATH6KL_FW_CAPABILITY_RSN_CAP_OVERRIDE,
		       ar->fw_capabilities))) {'''
    assert s.count(o)==1
    s=s.replace(o,'''	if (!(ht &&
	      (force_ht ||
	       test_bit(ATH6KL_FW_CAPABILITY_RSN_CAP_OVERRIDE,
			ar->fw_capabilities)))) {''')
    open(d+'cfg80211.c','w').write(s)

# 11n: die Firmware (API 1, ohne Faehigkeitsliste) meldet MCS 0-15, dazu die passende Ratentabelle waehlen
w=open(d+'wmi.c').read()
if 'AR6004_HW_3_0_VERSION' not in w:
    o='''	if (test_bit(ATH6KL_FW_CAPABILITY_RATETABLE_MCS15,
		     ar->fw_capabilities)) {'''
    assert w.count(o)==1
    w=w.replace(o,'''	/* An AR6004 hw3.0 firmware without a capability list reports MCS 0-15 too. */
	if (ar->version.target_ver == AR6004_HW_3_0_VERSION ||
	    test_bit(ATH6KL_FW_CAPABILITY_RATETABLE_MCS15,
		     ar->fw_capabilities)) {''')
    open(d+'wmi.c','w').write(w)
