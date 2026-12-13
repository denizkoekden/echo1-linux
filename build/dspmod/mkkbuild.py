# SPDX-License-Identifier: GPL-2.0-only
# Erzeugt dsplink/Kbuild: die Dateien, aus denen auch Amazons dsplinkk.ko besteht, Schalter aus TIs CURRENTCFG.MK (im Ordner dsplink/ starten)
import os, re
FS = """
gpp/src/arch/CFG_map
gpp/src/arch/dsp
gpp/src/arch/OMAP3530/shmem/Linux/omap3530_phy_shmem
gpp/src/arch/OMAP3530/shmem/Linux/omap3530_dspclk
gpp/src/arch/OMAP3530/omap3530
gpp/src/arch/OMAP3530/omap3530_hal
gpp/src/arch/OMAP3530/omap3530_hal_intgen
gpp/src/arch/OMAP3530/omap3530_hal_mmu
gpp/src/arch/OMAP3530/omap3530_hal_pwr
gpp/src/arch/OMAP3530/omap3530_hal_boot
gpp/src/arch/OMAP3530/omap3530_map
gpp/src/ldrv/ldrv
gpp/src/ldrv/ldrv_proc
gpp/src/ldrv/DRV/ldrv_drv
gpp/src/ldrv/DRV/shm_drv
gpp/src/ldrv/IPS/ldrv_ips
gpp/src/ldrv/IPS/ips
gpp/src/ldrv/SMM/ldrv_smm
gpp/src/ldrv/POOLS/ldrv_pool
gpp/src/ldrv/POOLS/sma_pool
gpp/src/ldrv/ldrv_msgq
gpp/src/ldrv/MQT/ldrv_mqt
gpp/src/ldrv/MQT/zcpy_mqt
gpp/src/ldrv/ldrv_chnl
gpp/src/ldrv/ldrv_chirps
gpp/src/ldrv/DATA/ldrv_data
gpp/src/ldrv/DATA/zcpy_data
gpp/src/ldrv/RINGIO/ldrv_ringio
gpp/src/ldrv/MPCS/ldrv_mpcs
gpp/src/ldrv/MPLIST/ldrv_mplist
gpp/src/ldrv/Linux/ldrv_os
gpp/src/ldrv/Linux/ldrv_mpcs_os
gpp/src/gen/gen_utils
gpp/src/gen/list
gpp/src/gen/idm
gpp/src/gen/trc
gpp/src/gen/linklog
gpp/src/gen/coff
gpp/src/gen/no_loader
gpp/src/gen/coff_64x
gpp/src/gen/coff_55x
gpp/src/gen/coff_int
gpp/src/gen/coff_mem
gpp/src/gen/coff_shm
gpp/src/gen/coff_file
gpp/src/osal/osal
gpp/src/osal/kfile
gpp/src/osal/kfile_pseudo
gpp/src/osal/Linux/prcs
gpp/src/osal/Linux/user
gpp/src/osal/Linux/print
gpp/src/osal/Linux/2.6.18/mem
gpp/src/osal/Linux/2.6.18/isr
gpp/src/osal/Linux/2.6.18/dpc
gpp/src/osal/Linux/2.6.18/sync
gpp/src/osal/Linux/2.6.18/kfiledef
gpp/src/osal/Linux/2.6.18/notify_knl
gpp/src/pmgr/pmgr_chnl
gpp/src/pmgr/pmgr_proc
gpp/src/pmgr/pmgr_msgq
gpp/src/pmgr/Linux/2.6.18/drv_pmgr
""".split()
for f in FS: assert os.path.isfile(f + '.c'), f
cfg = open('config/BUILD/CURRENTCFG.MK').read()
inc = re.search(r'TI_DSPLINK_GPP_INC_PATH := (.*)', cfg).group(1).replace('${DSPLINK}', '$(src)').split()
d = list(dict.fromkeys(re.search(r'TI_DSPLINK_GPP_DEFINES := (.*)', cfg).group(1).split()))
open('Kbuild', 'w').write("obj-m := dsplinkk.o\ndsplinkk-y := " + " \\\n\t".join(f + '.o' for f in FS) + "\n"
    "ccflags-y := " + " ".join('-D' + x for x in d) + " -DTRACE_KERNEL \\\n\t" + " \\\n\t".join('-I' + x for x in inc if os.path.isdir(x.replace('$(src)', '.'))) + "\n"
    "ccflags-y += -std=gnu11 -Wno-missing-prototypes -Wno-missing-declarations -Wno-unused-but-set-variable -Wno-unused-variable\n")
print(len(FS), 'Dateien')
