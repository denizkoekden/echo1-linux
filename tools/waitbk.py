# SPDX-License-Identifier: GPL-2.0-only
import sys,time,re
L,t=sys.argv[1],int(sys.argv[2])
b=open(L,'rb').read(); p0=b.rfind(b'BK mmcblk1boot1 VERIFY'); e=time.time()+t; seen=0
while time.time()<e:
    d=open(L,'rb').read()[p0:]
    if sys.argv[3]=='read' and re.search(rb'BK mmcblk1 rc=',d): break
    if re.search(rb'BACKUP DONE|Segmentation|X-Loader|I/O error|Oops|BK mmcblk1 VERIFY FAIL',d): time.sleep(3); break
    time.sleep(2)
else: print('ZEITLIMIT')
print(time.strftime('%T')); print(re.sub(rb'[^\t\n -~]',b'',open(L,'rb').read()[p0:]).decode()[-4000:])
