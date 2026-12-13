// SPDX-License-Identifier: GPL-2.0
/*
 * Was Amazons Programme ausser den DSP-Treibern vom alten Kernel erwarten:
 * - Zaehler des Cortex-A8 aus dem Userspace lesbar (PMUSERENR)
 * - /proc/board_rev mit dem Namen der Platinenrevision (0x1a = EVT-3.2 laut Tabelle im Stock-Kernel)
 * Assisted-by: Claude:claude-opus-5-5
 */
#include <linux/cpu_pm.h>
#include <linux/module.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/smp.h>

static char *board_rev = "EVT-3.2";
module_param(board_rev, charp, 0444);

static int board_rev_show(struct seq_file *s, void *v)
{
	seq_printf(s, "%s\n", board_rev);
	return 0;
}

static void stockabi_set(u32 v)
{
	asm volatile("mcr p15, 0, %0, c9, c14, 0" : : "r" (v));
}

/* Nach MPU-OFF ist das Register wieder null */
static int stockabi_pm(struct notifier_block *nb, unsigned long cmd, void *p)
{
	if (cmd == CPU_PM_EXIT)
		stockabi_set(1);
	return NOTIFY_OK;
}

static struct notifier_block stockabi_nb = { .notifier_call = stockabi_pm };

static int __init stockabi_init(void)
{
	int r = cpu_pm_register_notifier(&stockabi_nb);

	if (r)
		return r;
	if (!proc_create_single("board_rev", 0444, NULL, board_rev_show)) {
		cpu_pm_unregister_notifier(&stockabi_nb);
		return -ENOMEM;
	}
	stockabi_set(1);	/* ein Kern */
	return 0;
}

static void __exit stockabi_exit(void)
{
	remove_proc_entry("board_rev", NULL);
	cpu_pm_unregister_notifier(&stockabi_nb);
	stockabi_set(0);
}

module_init(stockabi_init);
module_exit(stockabi_exit);
MODULE_DESCRIPTION("Amazon stock kernel ABI bits for the Echo audio stack");
MODULE_LICENSE("GPL");
