# SPDX-License-Identifier: GPL-2.0-only
# ath6kl: Modulparameter board_mac, Adresse aus bdata.bin statt aus dem OTP des Chips (wie Amazons Treiber)
d='/src/linux-7.4-rc6/drivers/net/wireless/ath/ath6kl/'
s=open(d+'init.c').read()
if 'board_mac' not in s:
    a='static int ath6kl_configure_target(struct ath6kl *ar)\n'
    if s.count(a)!=1: a='int ath6kl_configure_target(struct ath6kl *ar)\n'
    assert s.count(a)==1
    s=s.replace(a,'static bool board_mac;\nmodule_param(board_mac, bool, 0444);\nMODULE_PARM_DESC(board_mac, "AR6004: use the MAC address in the board data, not the one in the OTP");\n\n'+a)
    o='''	ath6kl_dbg(ATH6KL_DBG_TRC, "firmware mode set\\n");
'''
    assert s.count(o)==1
    s=s.replace(o,o+'''
	if (board_mac && ar->target_type == TARGET_TYPE_AR6004) {
		if (ath6kl_bmi_read_hi32(ar, hi_option_flag2, &param) ||
		    ath6kl_bmi_write_hi32(ar, hi_option_flag2,
					  param | HI_OPTION2_DISABLE_MAC_OTP)) {
			ath6kl_err("failed to turn off the OTP MAC address\\n");
			return -EIO;
		}
	}
''')
    open(d+'init.c','w').write(s)
t=open(d+'target.h').read()
if 'HI_OPTION2_DISABLE_MAC_OTP' not in t:
    o='#define HI_OPTION_MAC_ADDR_METHOD_SHIFT	3\n'
    assert t.count(o)==1
    open(d+'target.h','w').write(t.replace(o,o+'\n/* hi_option_flag2 */\n#define HI_OPTION2_DISABLE_MAC_OTP	0x40\n'))
