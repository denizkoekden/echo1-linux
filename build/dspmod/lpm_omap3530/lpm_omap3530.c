// SPDX-License-Identifier: GPL-2.0
/*
 * /dev/lpm0: schaltet die IVA2 (C64x+) des OMAP3530/DM3725 ein und aus.
 * Neu geschrieben nach der Schnittstelle von TIs Local Power Manager 1.24 (ioctl-Nummern, Zaehlung je Datei).
 * connect/disconnect melden nur Erfolg, setPowerState und resume gibt es nicht.
 * Assisted-by: Claude:claude-opus-5-5
 */
#include <linux/delay.h>
#include <linux/fs.h>
#include <linux/io.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/pm_qos.h>
#include <linux/slab.h>

#define LPM_CONNECT	0x10001000
#define LPM_DISCONNECT	0x10001001
#define LPM_OFF		0x10001002
#define LPM_ON		0x10001003
#define LPM_SET		0x10001006
#define LPM_CLEAR	0x10001007
#define LPM_REFOVR	0x1		/* Flag aus lpm.h: ohne Zaehlung schalten */

/* Offsets: cm 0x48004000, prm 0x48306000, scm 0x48002400 */
#define CM_FCLKEN	0x00
#define CM_CLKEN_PLL	0x04
#define CM_IDLEST	0x20
#define CM_IDLEST_PLL	0x24
#define CM_AUTOIDLE_PLL	0x34
#define CM_CLKSTCTRL	0x48
#define RM_RSTCTRL	0x50
#define RM_RSTST	0x58
#define PM_PWSTCTRL	0xe0
#define PM_PWSTST	0xe4
#define BOOTADDR	0x00
#define BOOTMOD		0x04

struct lpm_client {
	u32 flags;
	int refs;
};

static void __iomem *cm, *prm, *scm;
static DEFINE_MUTEX(lpm_lock);
static struct pm_qos_request lpm_qos;
static int lpm_refs;

static void wr(void __iomem *base, u32 off, u32 v)
{
	writel(v, base + off);
	readl(base + off);	/* Schreibpuffer leeren */
}

static int wait_for_reg(void __iomem *base, u32 off, u32 mask, u32 want, const char *what)
{
	int i;

	for (i = 0; i < 1000; i++) {
		if ((readl(base + off) & mask) == want)
			return 0;
		usleep_range(50, 100);
	}
	pr_err("lpm: %s: 0x%08x\n", what, readl(base + off));
	return -ETIMEDOUT;
}

static void lpm_off(void)
{
	wr(prm, RM_RSTCTRL, 7);
	wr(scm, BOOTMOD, 1);
	wr(scm, BOOTADDR, 0);
	wr(cm, CM_FCLKEN, 0);
	wr(prm, PM_PWSTCTRL, readl(prm + PM_PWSTCTRL) & ~3);
	wr(cm, CM_AUTOIDLE_PLL, 1);
	wr(cm, CM_CLKSTCTRL, 1);
	if (cpu_latency_qos_request_active(&lpm_qos))
		cpu_latency_qos_remove_request(&lpm_qos);
}

static int lpm_on(void)
{
	int r;

	/* Tiefer CPU-Leerlauf wuerde CORE und damit den DSP anhalten */
	if (!cpu_latency_qos_request_active(&lpm_qos))
		cpu_latency_qos_add_request(&lpm_qos, 0);
	wr(cm, CM_CLKSTCTRL, 0);
	wr(cm, CM_FCLKEN, 0);
	wr(prm, RM_RSTCTRL, 7);
	wr(cm, CM_AUTOIDLE_PLL, 0);
	wr(cm, CM_CLKEN_PLL, 0x17);
	r = wait_for_reg(cm, CM_IDLEST_PLL, 1, 1, "DPLL2 nicht gelockt");
	if (r)
		goto err;
	wr(prm, PM_PWSTCTRL, readl(prm + PM_PWSTCTRL) | 0x300003);
	wr(cm, CM_CLKSTCTRL, 2);
	r = wait_for_reg(prm, PM_PWSTST, 3, 3, "IVA2 bleibt aus");
	if (r)
		goto err;
	wr(cm, CM_CLKSTCTRL, 0);
	wr(cm, CM_FCLKEN, 1);
	writel(1 << 9, prm + RM_RSTST);		/* Status loeschen, Bit wird durch Schreiben geloescht */
	wr(prm, RM_RSTCTRL, 5);
	r = wait_for_reg(prm, RM_RSTST, 1 << 9, 1 << 9, "RST2 nicht geloest");
	if (!r)
		r = wait_for_reg(cm, CM_IDLEST, 1, 0, "IVA2 nicht aktiv");
	if (!r)
		return 0;
err:
	lpm_off();
	return r;
}

static int lpm_get(struct lpm_client *c)
{
	int r = 0;

	if (c->flags & LPM_REFOVR)
		return lpm_on();
	if (!lpm_refs)
		r = lpm_on();
	if (!r) {
		lpm_refs++;
		c->refs++;
	}
	return r;
}

static int lpm_put(struct lpm_client *c)
{
	if (c->flags & LPM_REFOVR) {
		lpm_off();
		return 0;
	}
	if (!c->refs)
		return -EINVAL;
	c->refs--;
	if (!--lpm_refs)
		lpm_off();
	return 0;
}

static long lpm_ioctl(struct file *f, unsigned int cmd, unsigned long arg)
{
	struct lpm_client *c = f->private_data;
	long r = 0;

	mutex_lock(&lpm_lock);
	switch (cmd) {
	case LPM_CONNECT:
	case LPM_DISCONNECT:
		break;
	case LPM_ON:
		r = lpm_get(c);
		break;
	case LPM_OFF:
		r = lpm_put(c);
		break;
	case LPM_SET:
		c->flags |= arg;
		break;
	case LPM_CLEAR:
		c->flags &= ~arg;
		break;
	default:
		pr_warn("lpm: ioctl 0x%x gibt es nicht\n", cmd);
		r = -ENOTTY;
	}
	mutex_unlock(&lpm_lock);
	pr_debug("lpm: %s ioctl 0x%x arg 0x%lx -> %ld\n", current->comm, cmd, arg, r);
	return r;
}

static int lpm_open(struct inode *i, struct file *f)
{
	f->private_data = kzalloc(sizeof(struct lpm_client), GFP_KERNEL);
	return f->private_data ? 0 : -ENOMEM;
}

static int lpm_release(struct inode *i, struct file *f)
{
	struct lpm_client *c = f->private_data;

	mutex_lock(&lpm_lock);
	if (c->refs) {
		lpm_refs -= c->refs;
		if (!lpm_refs)
			lpm_off();
	}
	mutex_unlock(&lpm_lock);
	kfree(c);
	return 0;
}

static const struct file_operations lpm_fops = {
	.owner = THIS_MODULE,
	.open = lpm_open,
	.release = lpm_release,
	.unlocked_ioctl = lpm_ioctl,
};

static struct miscdevice lpm_dev = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "lpm0",
	.fops = &lpm_fops,
};

static void lpm_unmap(void)
{
	if (cm)
		iounmap(cm);
	if (prm)
		iounmap(prm);
	if (scm)
		iounmap(scm);
}

static int __init lpm_init(void)
{
	int r = -ENOMEM;

	cm = ioremap(0x48004000, 0x100);
	prm = ioremap(0x48306000, 0x100);
	scm = ioremap(0x48002400, 0x10);
	if (cm && prm && scm)
		r = misc_register(&lpm_dev);
	if (r)
		lpm_unmap();
	return r;
}

static void __exit lpm_exit(void)
{
	misc_deregister(&lpm_dev);
	lpm_off();
	lpm_unmap();
}

module_init(lpm_init);
module_exit(lpm_exit);
MODULE_DESCRIPTION("IVA2 power control for DSPLink on OMAP3");
MODULE_LICENSE("GPL");
