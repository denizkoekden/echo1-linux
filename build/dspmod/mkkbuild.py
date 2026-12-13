# Erzeugt dsplink/Kbuild: Dateiliste aus Amazons dsplinkk.ko, Schalter aus TIs CURRENTCFG.MK (im Ordner dsplink/ starten)
import re,subprocess,glob,os
ko=subprocess.run("strings -a ../../../dsp/stock/rootfs/lib/modules/2.6.37/dsplinkk.ko | grep -E '^[A-Za-z0-9_]+\\.c$'",shell=True,capture_output=True,text=True).stdout.split()
fs=[]
for f in ko:
    n=[p for p in glob.glob('**/'+f,recursive=True) if not re.search(r'samples|DM6|DA8|2530|DRA|DRX|TNET|^dsp/',p)]
    assert len(n)==1,(f,n)
    if n[0] not in fs: fs.append(n[0])
cfg=open('config/BUILD/CURRENTCFG.MK').read()
inc=re.search(r'TI_DSPLINK_GPP_INC_PATH := (.*)',cfg).group(1).replace('${DSPLINK}','$(src)').split()
d=list(dict.fromkeys(re.search(r'TI_DSPLINK_GPP_DEFINES := (.*)',cfg).group(1).split()))
open('Kbuild','w').write("obj-m := dsplinkk.o\ndsplinkk-y := "+" \\\n\t".join(f[:-2]+'.o' for f in fs)+"\n"
 "ccflags-y := "+" ".join('-D'+x for x in d)+" -DTRACE_KERNEL \\\n\t"+" \\\n\t".join('-I'+x for x in inc if os.path.isdir(x.replace('$(src)','.')))+"\n"
 "ccflags-y += -std=gnu11 -Wno-missing-prototypes -Wno-missing-declarations -Wno-unused-but-set-variable -Wno-unused-variable\n")
print(len(fs),'Dateien')
