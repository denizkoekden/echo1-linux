# SPDX-License-Identifier: GPL-2.0-only
import sys,time,re
L,C=sys.argv[1:3]
def rd(p):
    with open(L,'rb') as f: f.seek(p); return f.read()
def send(s):
    with open(C,'a') as f: f.write(s+'\n')
def wait(p,pat,t):
    e=time.time()+t
    while time.time()<e:
        if re.search(pat,rd(p)): return True
        time.sleep(.3)
    return False
def out(p): print(re.sub(rb'[^\t\n -~]',b'',rd(p)).decode()[-5000:]); sys.exit()
p0=len(rd(0))
if not wait(p0,rb'Dec 1\d 2026[\s\S]*uboot > ',3500): print('kein U-Boot-Prompt'); out(p0)
time.sleep(1.5); p=len(rd(0)); send(''); send('fatload mmc 0:1 0x84000000 uImage')
if not wait(p,rb'\d+ bytes read',90): out(p0)
time.sleep(.5); p=len(rd(0)); send('bootm 0x84000000')
if not wait(p,rb'=== READY ===',90): out(p)
time.sleep(150); q=len(rd(0))
send('uptime; busybox true && echo STABIL$((1+1)); cat /sys/block/mmcblk1/ro'); time.sleep(5)
if not re.search(rb'STABIL2',rd(q)) or b'Segmentation' in rd(p): print('INSTABIL'); out(p)
send("date -s '%s'"%time.strftime('%Y-%m-%d %H:%M:%S',time.gmtime()))
send('mount -t vfat /dev/mmcblk0p1 /mnt/sd && df -h /mnt/sd && emmc-backup')
wait(q,rb'BK mmcblk1boot1 VERIFY \w+|Segmentation|ount: ',180); time.sleep(3); out(q)
