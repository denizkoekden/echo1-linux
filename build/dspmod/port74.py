#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""port74.py: TIs DSPLink 1.65.01.06 (GPP-Kernelteil) auf Linux 7.4 umbauen. Im Ordner dsplink/ starten, laeuft genau einmal."""
import re, sys
from pathlib import Path

def ed(f, *pairs):
    p = Path(f); s = p.read_text(encoding='latin-1')
    for a, b, *n in pairs:
        want = n[0] if n else 1
        c = s.count(a)
        if c != want: sys.exit(f'{f}: {c}x statt {want}x: {a[:70]!r}')
        s = s.replace(a, b)
    p.write_text(s, encoding='latin-1')

def fn(f, name, body):
    """Rumpf einer Funktion ersetzen (Definition beginnt mit 'name (' am Zeilenanfang)."""
    p = Path(f); s = p.read_text(encoding='latin-1')
    m = [x for x in re.finditer(r'^' + name + r' \((?:[^;{]*?)\)\s*\n\{', s, re.M)]
    if len(m) != 1: sys.exit(f'{f}: {name} {len(m)}x')
    e = s.index('\n}\n', m[0].end())
    p.write_text(s[:m[0].end()] + '\n' + body.strip('\n') + s[e:], encoding='latin-1')

O = 'gpp/src/osal/Linux/'; N = O + '2.6.18/'

# --- Version wie Amazons Firmware
ed('gpp/inc/usr/version.h', ('"1.65.01.06"', '"1.65.01.05_eng"'))

# --- user.c, print.c
ed(O + 'user.c', ('asm/uaccess.h', 'linux/uaccess.h'))
ed(O + 'print.c', ('<stdarg.h>', '<linux/stdarg.h>'))
fn(O + 'print.c', 'PRINT_Printf', '''
    struct va_format vaf ;
    va_list          args ;

    if (format [0] == '<' && format [1] != 0 && format [2] == '>') {
        format += 3 ;
    }
    va_start (args, format) ;
    vaf.fmt = format ;
    vaf.va  = &args ;
    printk (KERN_WARNING "dsplink: %pV", &vaf) ;
    va_end (args) ;''')

# --- mem.c: kohaerenter Speicher braucht ein Geraet
ed(N + 'mem.c', ('ioremap_nocache', 'ioremap'),
   ('dma_free_coherent (NULL,', 'dma_free_coherent (DSPLINK_Dev,'))
s = Path(N + 'mem.c').read_text(encoding='latin-1')
s, n = re.subn(r'dma_alloc_coherent \(\s*NULL,', 'dma_alloc_coherent (DSPLINK_Dev,', s); assert n == 1
s, n = re.subn(r'(#define\s+COMPONENT_ID)', r'extern struct device * DSPLINK_Dev ;\n\n\1', s, count=1); assert n == 1
Path(N + 'mem.c').write_text(s, encoding='latin-1')

# --- sync.c: Sperren nicht durch Signale abbrechen (Ergebnis wurde nie geprueft)
s = Path(N + 'sync.c').read_text(encoding='latin-1')
s, n = re.subn(r'(\w+)\s*=\s*mutex_lock_interruptible \(', r'mutex_lock (', s); assert n == 3, n
Path(N + 'sync.c').write_text(s, encoding='latin-1')

# --- dpc.c
ed(N + 'dpc.c', ('if (DpcArray [index].task != NULL)', 'if (!IS_ERR_OR_NULL (DpcArray [index].task))'))

# --- isr.c: Hardware-Interruptnummer ueber den Interruptcontroller abbilden
s = Path(N + 'isr.c').read_text(encoding='latin-1')
s = s.replace('#include <asm/irq.h>', '#include <linux/irqdomain.h>\n#include <linux/of.h>\n#include <linux/of_irq.h>\n#include <asm/irq.h>', 1)
s, n = re.subn(r'(?:,\s*struct pt_regs \*(?: regs)?)\)', ')', s); assert n == 2, n
s, n = re.subn(r'\(Void\*\)\s*&ISR_Callback', 'ISR_Callback', s); assert n >= 2, n
s, n = re.subn(r'request_irq \(isrObj->irq,', 'request_irq (ISR_virq (isrObj->irq),', s); assert n >= 2, n
for k in ('free_irq', 'disable_irq', 'enable_irq'):
    s, n = re.subn(r'\b' + k + r' \(isrObj->irq', k + ' (ISR_virq (isrObj->irq)', s); assert n == 1, (k, n)
s, n = re.subn(r'(STATIC\s+Bool\s+ISR_IsInitialized)', '''/* Nummer am OMAP3-Interruptcontroller -> Linux-Interrupt */
static unsigned int ISR_virq (int hwirq)
{
    struct of_phandle_args a = { .args_count = 1 } ;
    unsigned int virq ;

    a.np = of_find_compatible_node (NULL, NULL, "ti,omap3-intc") ;
    if (a.np == NULL) {
        return 0 ;
    }
    a.args [0] = hwirq ;
    virq = irq_create_of_mapping (&a) ;
    of_node_put (a.np) ;
    return virq ;
}

\\1''', s, count=1); assert n == 1
Path(N + 'isr.c').write_text(s, encoding='latin-1')

# --- kfiledef.c: ohne set_fs
ed(N + 'kfiledef.c', ('#include <asm/segment.h>\n', ''), ('asm/uaccess.h', 'linux/uaccess.h'))
s = Path(N + 'kfiledef.c').read_text(encoding='latin-1')
s = re.sub(r'\n#define\s+SEEK_(SET|CUR|END)\b.*', '', s)
s, n = re.subn(r'\n    Pstr\s+fileName\s*;', '', s, count=1); assert n == 1
Path(N + 'kfiledef.c').write_text(s, encoding='latin-1')
fn(N + 'kfiledef.c', 'KFILEDEF_Open', '''
    KFILEDEF_Object * fileObj ;
    struct file *     f ;

    if (   (fileName == NULL) || (fileName [0] == 0)
        || (fileHandlePtr == NULL) || (mode == NULL) || (mode [0] != 'r')) {
        return DSP_EINVALIDARG ;
    }
    *fileHandlePtr = NULL ;
    fileObj = NULL ;
    if (DSP_FAILED (MEM_Alloc ((Void **) &fileObj,
                               sizeof (KFILEDEF_Object),
                               MEM_DEFAULT))) {
        return DSP_EMEMORY ;
    }
    f = filp_open (fileName, O_RDONLY, 0) ;
    if (IS_ERR (f)) {
        FREE_PTR (fileObj) ;
        return DSP_EFILE ;
    }
    fileObj->fileDesc = f ;
    fileObj->size     = (Uint32) i_size_read (file_inode (f)) ;
    fileObj->curPos   = 0 ;
    *fileHandlePtr    = (Void *) fileObj ;
    return DSP_SOK ;''')
fn(N + 'kfiledef.c', 'KFILEDEF_Close', '''
    KFILEDEF_Object * fileObj = (KFILEDEF_Object *) fileHandle ;

    if (fileObj == NULL) {
        return DSP_EFILE ;
    }
    filp_close (fileObj->fileDesc, NULL) ;
    FREE_PTR (fileObj) ;
    return DSP_SOK ;''')
fn(N + 'kfiledef.c', 'KFILEDEF_Read', '''
    KFILEDEF_Object * fileObj = (KFILEDEF_Object *) fileHandle ;
    Uint32            len = size * count ;
    loff_t            pos ;

    if ((buffer == NULL) || (fileObj == NULL)) {
        return DSP_EINVALIDARG ;
    }
    if (len == 0) {
        return DSP_SOK ;
    }
    pos = fileObj->curPos ;
    if ((pos + len) > fileObj->size) {
        return DSP_ERANGE ;
    }
    if (kernel_read (fileObj->fileDesc, buffer, len, &pos) != len) {
        return DSP_EFILE ;
    }
    fileObj->curPos += len ;
    return DSP_SOK ;''')
fn(N + 'kfiledef.c', 'KFILEDEF_Seek', '''
    KFILEDEF_Object * fileObj = (KFILEDEF_Object *) fileHandle ;
    s64               pos ;

    if (fileObj == NULL) {
        return DSP_EFILE ;
    }
    switch (origin) {
    case KFILE_SeekSet: pos = offset ;                          break ;
    case KFILE_SeekCur: pos = (s64) fileObj->curPos + offset ;  break ;
    case KFILE_SeekEnd: pos = (s64) fileObj->size + offset ;    break ;
    default:            return DSP_EINVALIDARG ;
    }
    if ((pos < 0) || (pos > fileObj->size)) {
        return DSP_ERANGE ;
    }
    fileObj->curPos = (Uint32) pos ;
    return DSP_SOK ;''')

# --- Registerzugriff: Warteschleifen begrenzen
WAIT = '''{
                Uint32 n = 100000 ;
                while (((REG (%s) & 1) == 0) && (--n != 0)) {
                    udelay (1) ;
                }
                if (n == 0) {
                    PRINT_Printf ("%s-Reset haengt\\n") ;
                    status = DSP_EFAIL ;
                }
            }'''
H = 'gpp/src/arch/OMAP3530/'
for f, reg, name in ((H + 'omap3530_hal_intgen.c', 'halObject->mailboxBase + MAILBOX_SYSSTATUS_OFFSET', 'Mailbox'),
                     (H + 'omap3530_hal_mmu.c', 'halObject->mmuBase + MMU_SYSSTATUS_OFFSET', 'MMU')):
    s = Path(f).read_text(encoding='latin-1')
    s, n = re.subn(r'while\s*\(\s*\(REG \(' + re.escape(reg) + r'\) & 1 \) == 0 \)\s*\{.*?\}', lambda m: WAIT % (reg, name), s, flags=re.S)
    if n != 1: sys.exit(f'{f}: Warteschleife {n}x')
    s = s.replace('#include <dsplink.h>', '#include <linux/delay.h>\n#include <dsplink.h>', 1)
    Path(f).write_text(s, encoding='latin-1')

# --- Handshake: Zeitgrenze statt Schleifenzaehler
S = 'gpp/src/ldrv/DRV/shm_drv.c'
s = Path(S).read_text(encoding='latin-1')
m = re.search(r'while \(\s*\(ctrlPtr->handshakeDsp != dspHandshake\)\s*&&\s*DSP_SUCCEEDED \(status\)\) \{', s)
e = s.index('break ;', m.end())
s = s[:m.start()] + '''while (ctrlPtr->handshakeDsp != dspHandshake) {
                if (++i > 20000) {
                    PRINT_Printf ("Handshake: DSP 0x%x statt 0x%x\\n",
                                  ctrlPtr->handshakeDsp, dspHandshake) ;
                    status = DSP_ETIMEOUT ;
                    break ;
                }
                usleep_range (500, 600) ;
            }
            ''' + s[e:]
s = s.replace('#include <dsplink.h>', '#include <linux/delay.h>\n#include <dsplink.h>', 1)
Path(S).write_text(s, encoding='latin-1')

# --- DSP-Takt aus den DPLL2-Registern (CM_CLKSEL1/2_PLL_IVA2, Quarz 19,2 MHz)
p = H + 'shmem/Linux/omap3530_dspclk.c'
s = Path(p).read_text(encoding='latin-1')
s = s.replace('#include <linux/clk.h>', '#include <linux/clk.h>\n#include <linux/io.h>', 1)
Path(p).write_text(s, encoding='latin-1')
fn(p, 'OMAP3530_getDspClkRate', '''
    void __iomem * cm = ioremap (0x48004000, 0x100) ;
    Uint32         a, b, khz ;

    if (cm == NULL) {
        return DSP_EFAIL ;
    }
    a = readl (cm + 0x40) ;
    b = readl (cm + 0x44) & 0x1F ;
    iounmap (cm) ;
    khz = 19200 * ((a >> 8) & 0x7FF) / ((a & 0x7F) + 1) / (b ? b : 1) ;
    if ((khz < 90000) || (khz > 1000000)) {
        khz = 520000 ;
    }
    pr_info ("dsplink: DSP-Takt %u kHz\\n", khz) ;
    *cpuFreq = khz ;
    return DSP_SOK ;''')

# --- drv_pmgr.c
D = 'gpp/src/pmgr/Linux/2.6.18/drv_pmgr.c'
ed(D, ('#include <asm/uaccess.h>', '#include <linux/uaccess.h>\n#include <linux/slab.h>\n#include <linux/platform_device.h>\n#include <linux/dma-mapping.h>\n#include <linux/moduleparam.h>'),
   ('class_create(THIS_MODULE, "dsplink")', 'class_create("dsplink")'))
s = Path(D).read_text(encoding='latin-1')
s, n = re.subn(r'PRINT_Printf \("DSPLINK Module \(%s\) created.*?;', 'pr_info ("dsplink: %s, portiert auf Linux 7.4\\\\n", DSPLINK_VERSION) ;', s, count=1, flags=re.S); assert n == 1
s, n = re.subn(r'STATIC struct file_operations driverOps = \{.*?\} ;', '''STATIC const struct file_operations driverOps = {
    .owner          = THIS_MODULE,
    .open           = DRV_Open,
    .flush          = DRV_Flush,
    .release        = DRV_Release,
    .unlocked_ioctl = DRV_Ioctl,
    .mmap           = DRV_Mmap,
    .read           = DRV_Read,
    .fop_flags      = FOP_UNSIGNED_OFFSET,  /* alte libc erweitert Offsets vorzeichenbehaftet */
} ;

struct device * DSPLINK_Dev ;
STATIC struct platform_device * DRV_Pdev ;
STATIC bool trace ;
module_param (trace, bool, 0644) ;
MODULE_PARM_DESC (trace, "jeden ioctl protokollieren") ;
MODULE_DESCRIPTION ("TI DSPLink 1.65.01, portiert auf Linux 7.4") ;

#include "drv_user.inc"''', s, count=1, flags=re.S); assert n == 1
s = re.sub(r'(DRV_Read \(struct file \* filp, char) \* dst', r'\1 __user * dst', s)
s = re.sub(r'^int(\s+DRV_Read)', r'ssize_t\1', s, flags=re.M)
s, n = re.subn(r'status = DRV_CallAPI \(cmd, \(CMD_Args \*\) &apiArgs\) ;', 'status = DRV_CallUser (cmd, &apiArgs) ;', s); assert n == 1
s, n = re.subn(r'(\n    status = OSAL_Initialize \(\) ;)', '''
    BUILD_BUG_ON (sizeof (CMD_Args) != 0x18) ;
    DRV_Pdev = platform_device_register_simple ("dsplink", -1, NULL, 0) ;
    if (IS_ERR (DRV_Pdev)) {
        return PTR_ERR (DRV_Pdev) ;
    }
    DSPLINK_Dev = &DRV_Pdev->dev ;
    result = dma_coerce_mask_and_coherent (DSPLINK_Dev, DMA_BIT_MASK (32)) ;
    if (result != 0) {
        platform_device_unregister (DRV_Pdev) ;
        return result ;
    }
\\1''', s, count=1); assert n == 1
Path(D).write_text(s, encoding='latin-1')
fn(D, 'DRV_Mmap', '''
    unsigned long phys = (vma->vm_pgoff & (~0UL >> PAGE_SHIFT)) << PAGE_SHIFT ;
    unsigned long size = vma->vm_end - vma->vm_start ;

    /* nur DSP-Speicher und die Kanaltabelle */
    if (!(   (phys >= 0x8DA00000UL) && (phys < 0x90000000UL)
          && (size <= 0x90000000UL - phys))
#if defined (CHNL_COMPONENT)
        && !(   (phys == (unsigned long) DRV_MemAllocAttrs.physicalAddress)
             && (size <= PAGE_SIZE))
#endif
       ) {
        pr_warn ("dsplink: mmap 0x%lx+0x%lx abgelehnt\\n", phys, size) ;
        return -EPERM ;
    }
    vma->vm_page_prot = pgprot_noncached (vma->vm_page_prot) ;
    return remap_pfn_range (vma, vma->vm_start, phys >> PAGE_SHIFT, size,
                            vma->vm_page_prot) ? -EAGAIN : 0 ;''')
s = Path(D).read_text(encoding='latin-1')
i = s.index('DRV_FinalizeModule (void)\n{'); j = s.index('\n}\n', i)
s = s[:j] + '\n    platform_device_unregister (DRV_Pdev) ;' + s[j:]
Path(D).write_text(s, encoding='latin-1')

# --- Semaphore: beim Loeschen erst alle Wartenden wecken und gehen lassen (sonst Zugriff auf freien Speicher beim Beenden)
ed(N + 'sync.c',
   ('    wait_queue_head_t list      ;\n    Uint32            value     ;\n} ;',
    '    wait_queue_head_t list      ;\n    Uint32            value     ;\n    atomic_t          users     ;\n} ;'),
   ('            (*semObj)->value = 0u ;\n            init_waitqueue_head (&(*semObj)->list) ;',
    '            (*semObj)->value = 0u ;\n            atomic_set (&(*semObj)->users, 0) ;\n            init_waitqueue_head (&(*semObj)->list) ;'),
   ('        semObj->signature = SIGN_NULL ;\n        status = FREE_PTR (semObj) ;',
    '        WRITE_ONCE (semObj->signature, SIGN_NULL) ;\n'
    '        /* Let every waiter leave before the memory goes */\n'
    '        smp_mb () ;\n'
    '        while (atomic_read (&semObj->users) != 0) {\n'
    '            wake_up_all (&semObj->list) ;\n'
    '            schedule_timeout_uninterruptible (1) ;\n'
    '        }\n'
    '        status = FREE_PTR (semObj) ;'),
   ('    TRC_2ENTER ("SYNC_WaitSEM", semObj, timeout) ;\n',
    '    TRC_2ENTER ("SYNC_WaitSEM", semObj, timeout) ;\n\n'
    '    if (semObj == NULL) {\n        return DSP_EPOINTER ;\n    }\n'
    '    atomic_inc (&semObj->users) ;\n    smp_mb__after_atomic () ;\n'),
   ('                set_current_state (TASK_INTERRUPTIBLE) ;\n                preempt_disable ();\n                if (semObj->value != 0) {',
    '                set_current_state (TASK_INTERRUPTIBLE) ;\n'
    '                if (READ_ONCE (semObj->signature) != SIGN_SYNC) {\n                    status = DSP_EFAIL ;\n                    break ;\n                }\n'
    '                preempt_disable ();\n                if (semObj->value != 0) {', 2),
   ('    TRC_1LEAVE ("SYNC_WaitSEM", status) ;', '    smp_mb__before_atomic () ;\n    atomic_dec (&semObj->users) ;\n\n    TRC_1LEAVE ("SYNC_WaitSEM", status) ;'))
ed(N + 'notify_knl.c',
   # uBuf gehoert nach dem Signal dem Leser
   ('                        if (uBuf->eventNo == (Uint32) -1) {\n                            SYNC_WaitSEM',
    '                        if (eventNo == (Uint32) -1) {\n                            SYNC_WaitSEM'),
   # nach dem Warten kann der Eintrag schon geraeumt sein
   ('                                           SYNC_WAITFOREVER) ;\n                    SYNC_SpinLockStartEx (UEVENT_state [i].lock) ;\n                }\n                SYNC_SpinLockEndEx (UEVENT_state [i].lock, 0u) ;',
    '                                           SYNC_WAITFOREVER) ;\n                }\n                else {\n                    SYNC_SpinLockEndEx (UEVENT_state [i].lock, 0u) ;\n                }'))

# --- Pool beim Freigeben schon geschlossen: Fehler melden statt Nullzeiger folgen
ed('gpp/src/ldrv/POOLS/ldrv_pool.c',
   ('''    /* Check is needed to ensure that GPP-DSP pool configuration mismatch does
     * not cause a crash.
     */
    if (poolNo < poolState->numPools) {
        poolInfo = &(poolState->poolInfo [poolNo]) ;
        status = poolInfo->interface->free (''',
    '''    /* Check is needed to ensure that GPP-DSP pool configuration mismatch does
     * not cause a crash, nor a pool closed by another thread.
     */
    if (   (poolNo < poolState->numPools)
        && (poolState->poolInfo != NULL)
        && (poolState->poolInfo [poolNo].interface != NULL)) {
        poolInfo = &(poolState->poolInfo [poolNo]) ;
        status = poolInfo->interface->free ('''))
print('ok')
