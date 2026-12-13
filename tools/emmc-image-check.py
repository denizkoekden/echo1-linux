# SPDX-License-Identifier: GPL-2.0-only
import gzip,sys,struct
P=[('gpt',0,256)]
for l in open(sys.argv[2]):
    a,n,s,c=l.split(); P.append((n.split('=')[1],int(s),int(c)))
f=gzip.open(sys.argv[1]); pos=0
for n,s,c in P:
    f.read((s*512)-pos) if s*512>pos else None
    pos=max(pos,s*512); left=c*512; nz=0; head=b''
    while left:
        b=f.read(min(1<<20,left))
        if not b: print('zu kurz'); break
        if len(head)<2048: head+=b[:2048]
        nz+=sum(1 for i in range(0,len(b),4096) if b[i:i+4096].strip(b'\0')); left-=len(b); pos+=len(b)
    t=''
    if head[1080:1082]==b'\x53\xef':
        bc,fr=struct.unpack('<I',head[1028:1032])[0],struct.unpack('<I',head[1036:1040])[0]; bs=1024<<struct.unpack('<I',head[1048:1052])[0]
        t=f'ext, {bc*bs>>20} MB, belegt {(bc-fr)*bs>>20} MB'
    elif head[512:520]==b'EFI PART': t='GPT'
    elif head[:4]==b'\x27\x05\x19\x56': t='uImage'
    print(f'{n:9} {c*512>>20:5} MB  nicht leer {nz*4096/1048576:7.1f} MB  {t}')
while True:
    b=f.read(1<<20)
    if not b: break
    pos+=len(b)
print('gesamt',pos,7634944*512,pos==7634944*512)
