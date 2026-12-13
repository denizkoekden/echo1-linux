// SPDX-License-Identifier: GPL-2.0
/*
 * cmemk: TI-CMEM-kompatibler Treiber fuer aktuelle Kernel (nur Heap, ein Block).
 * ioctl-ABI nach TI linuxutils 3.21.00.04 (cmem.h, Version 0x03000100), Implementierung neu.
 * Assisted-by: Claude:claude-opus-5-5
 */
#include <linux/cleanup.h>
#include <linux/io.h>
#include <linux/ioport.h>
#include <linux/list.h>
#include <linux/miscdevice.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <asm/barrier.h>
#include <asm/cputype.h>

#define CMEM_VERSION	0x03000100U
#define F_WB		0x00010000
#define F_INV		0x00020000
#define F_CACHED	0x00080000
#define F_PHYS		0x00100000
enum { C_ALLOC = 1, C_ALLOCHEAP, C_FREE, C_GETPHYS, C_GETSIZE, C_GETPOOL, C_CACHE,
       C_GETVERSION, C_GETBLOCK, C_REGUSER, C_GETNUMBLOCKS };

static unsigned long phys_start = 0x8d800000, phys_end = 0x8da00000;
module_param(phys_start, ulong, 0444);
module_param(phys_end, ulong, 0444);
static int allowOverlap, useHeapIfPoolUnavailable = 1;	/* nur fuer alte modprobe-Zeilen */
module_param(allowOverlap, int, 0444);
module_param(useHeapIfPoolUnavailable, int, 0444);

struct buf { struct list_head l, users; phys_addr_t phys; size_t size; bool cached; };
struct cuser { struct list_head l; struct file *f; };

static LIST_HEAD(bufs);			/* nach Adresse sortiert */
static DEFINE_MUTEX(lock);

/* first fit; liefert Adresse und Einfuegestelle (davor einhaengen), 0 = voll */
static phys_addr_t find_gap(size_t size, size_t align, struct list_head **before)
{
	phys_addr_t a = ALIGN(phys_start, align);
	struct buf *b;

	list_for_each_entry(b, &bufs, l) {
		if (a + size <= b->phys)
			break;
		a = ALIGN(b->phys + PAGE_ALIGN(b->size), align);
	}
	if (before)
		*before = &b->l;
	return size && a < phys_end && size <= phys_end - a ? a : 0;
}

static struct buf *find_buf(phys_addr_t phys)
{
	struct buf *b;

	list_for_each_entry(b, &bufs, l)
		if (b->phys == phys)
			return b;
	return NULL;
}

/*
 * Cache-Pflege bis zum Point of Coherency. Beim Cortex-A8 liegt auch L2 davor, eine aeussere
 * Cache-Ebene gibt es nicht.
 */
static void maint(unsigned long va, size_t size, unsigned int cmd)
{
	unsigned long line = 4UL << ((read_cpuid_cachetype() >> 16) & 0xf);
	unsigned long p = va & ~(line - 1), end = va + size;

	for (; p < end; p += line) {
		if ((cmd & (F_WB | F_INV)) == F_WB)
			asm volatile("mcr p15, 0, %0, c7, c10, 1" : : "r" (p));	/* clean */
		else if ((cmd & F_WB) || p < va || p + line > end)
			asm volatile("mcr p15, 0, %0, c7, c14, 1" : : "r" (p));	/* clean+inv */
		else
			asm volatile("mcr p15, 0, %0, c7, c6, 1" : : "r" (p));	/* inv */
	}
	dsb(sy);
}

/* Zeilen eines Cached-Puffers loswerden, bevor der Speicher neu vergeben wird */
static void flush_buf(struct buf *b)
{
	size_t len = PAGE_ALIGN(b->size);
	void *p = memremap(b->phys, len, MEMREMAP_WB);

	if (WARN_ON_ONCE(!p))
		return;
	maint((unsigned long)p, len, F_WB | F_INV);
	memunmap(p);
}

static void drop_user(struct buf *b, struct cuser *u)
{
	list_del(&u->l);
	kfree(u);
	if (list_empty(&b->users)) {
		if (b->cached)
			flush_buf(b);
		list_del(&b->l);
		kfree(b);
	}
}

static int add_user(struct buf *b, struct file *f)
{
	struct cuser *u = kmalloc(sizeof(*u), GFP_KERNEL);

	if (!u)
		return -ENOMEM;
	u->f = f;
	list_add(&u->l, &b->users);
	return 0;
}

static long do_alloc(struct file *f, size_t size, size_t align, bool cached, u32 __user *argp)
{
	struct list_head *before;
	struct buf *b;
	int ret;

	if (align == ~(size_t)0)	/* Codec Engine: Memory_DEFAULTALIGNMENT */
		align = PAGE_SIZE;
	if (size > phys_end - phys_start || (align & (align - 1)))
		return -EINVAL;
	guard(mutex)(&lock);
	b = kzalloc(sizeof(*b), GFP_KERNEL);
	if (!b)
		return -ENOMEM;
	INIT_LIST_HEAD(&b->users);
	b->size = size;
	b->cached = cached;
	b->phys = find_gap(PAGE_ALIGN(size), max_t(size_t, align, PAGE_SIZE), &before);
	ret = b->phys ? add_user(b, f) : -ENOMEM;
	if (ret) {
		pr_err("cmemk: kein Platz fuer %zu Byte\n", size);
		kfree(b);
		return ret;
	}
	list_add_tail(&b->l, before);
	return put_user((u32)b->phys, argp);
}

/* Nutzeradresse -> physisch, nur fuer PFN-Mappings (CMEM, DSPLink) und normale Seiten */
static int user_phys(unsigned long va, phys_addr_t *phys)
{
	struct vm_area_struct *vma;
	struct page *page;
	int ret = -EFAULT;

	mmap_read_lock(current->mm);
	vma = vma_lookup(current->mm, va);
	if (vma && (vma->vm_flags & VM_PFNMAP)) {
		*phys = ((phys_addr_t)vma->vm_pgoff << PAGE_SHIFT) + (va - vma->vm_start);
		ret = 0;
	}
	mmap_read_unlock(current->mm);
	if (ret && vma && get_user_pages_fast(va & PAGE_MASK, 1, 0, &page) == 1) {
		*phys = page_to_phys(page) + offset_in_page(va);
		put_page(page);
		ret = 0;
	}
	return ret;
}

/* Nur fuer PFN-Mappings: dort kann kein Seitenfehler auftreten */
static int cache_op(unsigned long va, size_t size, unsigned int cmd)
{
	unsigned long end = va + size;
	struct vm_area_struct *vma;
	unsigned int ua;
	int ret = -EINVAL;

	if (!size)
		return 0;
	if (end < va)
		return -EINVAL;
	mmap_read_lock(current->mm);
	vma = vma_lookup(current->mm, va);
	if (vma && (vma->vm_flags & VM_PFNMAP) && end <= vma->vm_end) {
		ua = uaccess_save_and_enable();
		maint(va, size, cmd);
		uaccess_restore(ua);
		ret = 0;
	}
	mmap_read_unlock(current->mm);
	if (ret)
		pr_warn_ratelimited("cmemk: Cache-Befehl %#x auf fremde Adresse %#lx+%#zx\n", cmd, va, size);
	return ret;
}

static long do_free(struct file *f, unsigned int cmd, u32 arg, u32 __user *argp)
{
	u32 out[2] = { 0, 0 };		/* poolid (Heap = Anzahl Pools = 0), size */
	phys_addr_t phys = arg;
	struct cuser *u;
	struct buf *b;

	if (!(cmd & F_PHYS) && user_phys(arg, &phys))
		return -EFAULT;
	guard(mutex)(&lock);
	b = find_buf(phys);
	if (!b)
		return -EFAULT;
	out[1] = b->size;
	list_for_each_entry(u, &b->users, l)
		if (u->f == f) {
			drop_user(b, u);
			return copy_to_user(argp, out, sizeof(out)) ? -EFAULT : 0;
		}
	return -EFAULT;
}

static long cmem_ioctl(struct file *f, unsigned int cmd, unsigned long arg)
{
	u32 __user *argp = (u32 __user *)arg;
	phys_addr_t phys;
	struct buf *b;
	u32 a[3];
	int ret;

	switch (cmd & 0xff) {		/* TI liest je nach Befehl 1 bis 3 Worte */
	case C_ALLOCHEAP:
		if (copy_from_user(a, argp, 12))
			return -EFAULT;
		ret = a[2] ? -EINVAL : do_alloc(f, a[0], a[1], cmd & F_CACHED, argp);
		if (ret)
			pr_warn("cmemk: alloc %u, Ausrichtung %#x, Block %d: %d\n", a[0], a[1], a[2], ret);
		return ret;
	case C_FREE:
		return get_user(a[0], argp) ? -EFAULT : do_free(f, cmd, a[0], argp);
	case C_GETPHYS:
		if (get_user(a[0], argp) || user_phys(a[0], &phys))
			return -EFAULT;
		return put_user((u32)phys, argp);
	case C_GETPOOL:			/* keine Pools: -2 = Heap benutzen */
		if (copy_from_user(a, argp, 8))
			return -EFAULT;
		if (a[1] || a[0] > phys_end - phys_start)
			return -EINVAL;
		scoped_guard(mutex, &lock)
			phys = find_gap(PAGE_ALIGN(a[0]), PAGE_SIZE, NULL);
		return phys && useHeapIfPoolUnavailable ? put_user(-2, (int __user *)argp) : -ENOMEM;
	case C_CACHE:
		return copy_from_user(a, argp, 8) ? -EFAULT : cache_op(a[0], a[1], cmd);
	case C_GETVERSION:
		return put_user(CMEM_VERSION, argp);
	case C_GETBLOCK:
		if (get_user(a[0], argp))
			return -EFAULT;
		if (a[0])
			return -EINVAL;
		a[0] = phys_start;
		a[1] = phys_end - phys_start;
		return copy_to_user(argp, a, 8) ? -EFAULT : 0;
	case C_REGUSER:
		if (get_user(a[0], argp))
			return -EFAULT;
		scoped_guard(mutex, &lock) {
			b = find_buf(a[0]);
			if (!b)
				return -EFAULT;
			ret = add_user(b, f);
			a[0] = b->size;
		}
		return ret ? ret : put_user(a[0], argp);
	case C_GETNUMBLOCKS:
		return put_user(1, argp);
	}
	pr_warn_ratelimited("cmemk: ioctl %#x nicht unterstuetzt\n", cmd);
	return -EINVAL;
}

static int cmem_mmap(struct file *f, struct vm_area_struct *vma)
{
	size_t len = vma->vm_end - vma->vm_start;
	struct buf *b;

	guard(mutex)(&lock);
	b = find_buf((phys_addr_t)vma->vm_pgoff << PAGE_SHIFT);
	if (!b || len > PAGE_ALIGN(b->size))
		return -EINVAL;
	if (!b->cached)
		vma->vm_page_prot = pgprot_noncached(vma->vm_page_prot);
	return remap_pfn_range(vma, vma->vm_start, vma->vm_pgoff, len, vma->vm_page_prot);
}

static int cmem_release(struct inode *i, struct file *f)
{
	struct buf *b, *bn;
	struct cuser *u, *un;
	bool last;

	guard(mutex)(&lock);
	list_for_each_entry_safe(b, bn, &bufs, l)
		list_for_each_entry_safe(u, un, &b->users, l) {
			if (u->f != f)
				continue;
			last = list_is_singular(&b->users);
			drop_user(b, u);
			if (last)
				break;		/* b ist frei */
		}
	return 0;
}

static const struct file_operations cmem_fops = {
	.owner = THIS_MODULE, .unlocked_ioctl = cmem_ioctl, .mmap = cmem_mmap, .release = cmem_release,
};
static struct miscdevice cmem_dev = { .minor = MISC_DYNAMIC_MINOR, .name = "cmem", .fops = &cmem_fops };

static int cmem_show(struct seq_file *s, void *v)
{
	struct buf *b;

	seq_printf(s, "Block 0: %#lx-%#lx\n", phys_start, phys_end);
	guard(mutex)(&lock);
	list_for_each_entry(b, &bufs, l)
		seq_printf(s, "%pa %zu %s\n", &b->phys, b->size, b->cached ? "cached" : "noncached");
	return 0;
}

static int __init cmem_init(void)
{
	size_t len = phys_end - phys_start;
	int ret;

	if (phys_end <= phys_start || !PAGE_ALIGNED(phys_start | phys_end))
		return -EINVAL;
	if (region_intersects(phys_start, len, IORESOURCE_SYSTEM_RAM, IORES_DESC_NONE) != REGION_DISJOINT) {
		pr_err("cmemk: %#lx-%#lx liegt im Linux-RAM\n", phys_start, phys_end);
		return -EBUSY;
	}
	if (!request_mem_region(phys_start, len, "cmem"))
		return -EBUSY;
	ret = misc_register(&cmem_dev);
	if (ret) {
		release_mem_region(phys_start, len);
		return ret;
	}
	proc_create_single("cmem", 0444, NULL, cmem_show);
	pr_info("cmemk: %#lx-%#lx bereit\n", phys_start, phys_end);
	return 0;
}

static void __exit cmem_exit(void)
{
	remove_proc_entry("cmem", NULL);
	misc_deregister(&cmem_dev);
	release_mem_region(phys_start, phys_end - phys_start);
}
module_init(cmem_init);
module_exit(cmem_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("TI CMEM compatible contiguous memory driver");
