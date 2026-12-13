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
p0=len(rd(0)); n=p0
if not wait(p0,rb'Dec 1\d 2026[\s\S]*uboot > ',3500): print('kein eigener U-Boot-Prompt')
else:
    time.sleep(1.5); p=len(rd(0)); send(''); send('fatload mmc 0:1 0x84000000 uImage')
    if wait(p,rb'\d+ bytes read',90):
        time.sleep(.5); p=len(rd(0)); send('bootm 0x84000000')
        wait(p,rb'=== READY ===|resetting|panic',90); time.sleep(4)
print(re.sub(rb'[^\t\n -~]',b'',rd(p0)).decode()[-28000:])
