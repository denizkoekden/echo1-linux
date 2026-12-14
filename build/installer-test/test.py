#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""test.py: techo5-install in QEMU an Kopien der Abbilder aus bild.sh durchspielen (Testkernel aus qemu-kernel.sh).
test.py [nur dieser Test ...]"""
import atexit, os, re, select, struct, subprocess, sys, time, zlib
H = os.path.dirname(os.path.abspath(__file__)); Q = os.environ.get('QEMU_DIR', H + '/../out/qemu'); IMG = H + '/../../techo5/out/image'
os.chdir(Q)
BOOT = 8 << 20   # die beiden Bootbereiche liegen im Abbild vor dem Nutzbereich
IDME, MAINA, MAINB = 67584, 362496, 2459648

def initrd():
    """INITRD des Echos, dazu die Ordner aus der eingebauten Initramfs des Echo-Kernels und ein Vorspann, der ttyAMA0 als ttyS0 anbietet"""
    f = (b'#!/bin/busybox.static sh\n/bin/busybox.static mount -t devtmpfs dev /dev\n'
         b'/bin/busybox.static ln -s ttyAMA0 /dev/ttyS0\n/bin/busybox.static umount /dev\n'
         b'/bin/busybox.static --install -s /bin\nexec /init\n')
    def e(n, d, m): return (b'070701' + b''.join(b'%08x' % x for x in (0, m, 0, 0, 1, 0, len(d), 0, 0, 0, 0, len(n) + 1, 0))
                            + n + b'\0').ljust((110 + len(n) + 1 + 3) & ~3, b'\0') + d.ljust((len(d) + 3) & ~3, b'\0')
    open('initrd', 'wb').write(open(IMG + '/INITRD', 'rb').read() + b''.join(e(x, b'', 0o40755) for x in (b'proc', b'sys', b'dev', b'tmp', b'run', b'root')) + e(b'virt', f, 0o100755) + e(b'TRAILER!!!', b'', 0))

class VM:
    def __init__(s, emmc, sd, args='', netz=False):
        c = ['qemu-system-arm', '-M', 'virt,highmem=off', '-cpu', 'cortex-a15', '-m', '180', '-nographic', '-no-reboot', '-nic', 'none',
             '-kernel', 'zImage-virt', '-initrd', 'initrd', '-append', 'console=ttyAMA0 rdinit=/virt loglevel=5 ' + args,
             '-device', 'sdhci-pci,id=h0', '-drive', f'if=none,id=e,format=raw,file={emmc}', '-device', f'emmc,drive=e,boot-partition-size={4 << 20}']
        if sd: c += ['-device', 'sdhci-pci,id=h1', '-drive', f'if=none,id=s,format=raw,file={sd}', '-device', 'sd-card,drive=s']
        if netz:
            c.remove('-no-reboot'); i = c.index('-nic'); c[i:i+2] = ['-netdev', 'user,id=n,hostfwd=tcp:127.0.0.1:2222-:22', '-device', 'virtio-net-pci,netdev=n']
        s.log = open('test.log', 'ab'); s.p = subprocess.Popen(c, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); s.b = b''; atexit.register(s.p.kill)
    def wait(s, rx, t=60):
        e = time.time() + t; rx = re.compile(rx.encode(), re.M)
        while True:
            m = rx.search(s.b)
            if m: o = s.b[:m.end()]; s.b = s.b[m.end():]; return o.decode(errors='replace').replace('\r', '')
            if time.time() > e: raise SystemExit(f'ZEIT: {rx.pattern}\n' + s.b.decode(errors='replace')[-3000:])
            if select.select([s.p.stdout], [], [], 1)[0]:
                d = os.read(s.p.stdout.fileno(), 65536)
                if not d: raise SystemExit('QEMU beendet\n' + s.b.decode(errors='replace')[-3000:])
                s.b += d; s.log.write(d); s.log.flush()
    def cmd(s, c, t=60):
        s.p.stdin.write((c + '; echo "ENDE=$?"\n').encode()); s.p.stdin.flush()
        o = s.wait(r'^ENDE=[0-9]+\r?\n', t); r = int(re.findall(r'^ENDE=(\d+)', o, re.M)[-1]); return r, o
    def aus(s):
        try: s.cmd('sync')
        finally: s.p.kill(); s.p.wait()

def kopie(a, b):
    if os.path.exists(b): os.unlink(b)
    subprocess.run(['cp', '-c', a, b], check=True)

def lies(f, sek, n=1):
    with open(f, 'rb') as d: d.seek(BOOT + sek * 512); return d.read(n * 512)

def schreib(f, sek, d):
    with open(f, 'r+b') as x: x.seek(BOOT + sek * 512); x.write(d)

def anders(a, b):
    """Sektoren, in denen sich zwei eMMC-Abbilder unterscheiden, ohne main-A"""
    r = []; n = 1 << 20
    with open(a, 'rb') as x, open(b, 'rb') as y:
        o = 0
        while True:
            p, q = x.read(n), y.read(n)
            if not p and not q: return r
            if p != q:
                for i in range(0, n, 512):
                    s = (o + i - BOOT) // 512
                    if p[i:i+512] != q[i:i+512] and not MAINA <= s < MAINB: r.append(s)
            o += n

def rettung(emmc, sd):
    v = VM(emmc, sd); v.wait(r'a root shell on the serial', 120); time.sleep(2); v.cmd('true'); return v

def marker(text):
    t = text.encode(); return struct.pack('<4I', 0x454d4449, 0, len(t), zlib.crc32(t)) + t

def merkersektor(f):
    """aktiver Sektor am Gerät, von dem das Backup stammt"""
    return IDME + 2074

ok = lambda n, b, o='': (print(('gut   ' if b else 'ROT   ') + n), b or (print(o), sys.exit(1)))

def t_ablehnen():
    "Fälle, in denen nichts geschrieben werden darf"
    S = merkersektor(None)
    def fall(name, aendern, befehl, muster, karte='sd.orig'):
        kopie('emmc.orig', 'e.img'); kopie(karte, 's.img'); aendern(); kopie('e.img', 'e.vor')
        v = rettung('e.img', 's.img'); r, o = v.cmd('echo install | techo5-install ' + befehl, 200); v.aus()
        ok(name, r != 0 and re.search(muster, o) and anders('e.vor', 'e.img') == [] and lies('e.vor', MAINA, 4096) == lies('e.img', MAINA, 4096), o)
    alt = lies('emmc.orig', S)
    neu = lambda t: (lambda m: schreib('e.img', S, m + alt[len(m):]))(marker(t))
    z = struct.unpack('<4I', alt[:16])[2]; txt = alt[16:16 + z].decode()
    fall('ohne Backup', lambda: None, 'install', 'no finished backup')
    fall('Fire OS auf main-A', lambda: neu(txt.replace('main-B', 'main-A')), 'install', 'start marker is not')
    fall('knowngood anders', lambda: neu(txt.replace('knowngood=main-B', 'knowngood=main-A')), 'install', 'start marker is not')
    fall('Prüfsumme des Merkers falsch', lambda: schreib('e.img', S, alt[:20] + b'X' + alt[21:]), 'install', 'checksum is wrong')
    fall('main-A belegt', lambda: schreib('e.img', MAINA, lies('e.img', MAINB, 2097152)), 'install', 'main-A is not empty')
    fall('undo ohne Installation', lambda: None, 'undo', 'start marker is not')
    def kaputt():
        with open('s.img', 'r+b') as f:
            d = f.read(200 << 20); i = d.find(open(IMG + '/karte/techo5/install/rootfs.tar.gz', 'rb').read(4096)); assert i > 0
            f.seek(i + 5_000_000); f.write(b'\xff' * 4096)
    fall('rootfs auf der Karte beschädigt', kaputt, 'install', 'missing or damaged')

def t_weg():
    "check, backup, install"
    kopie('emmc.orig', 'e.img'); kopie('sd.orig', 's.img')
    v = rettung('e.img', 's.img')
    r, o = v.cmd('techo5-install check', 120); ok('check', r == 0 and 'backup:        none' in o, o); print(o)
    r, o = v.cmd('techo5-install backup', 3600); ok('backup', r == 0 and 'backup is complete' in o, o); print(o)
    r, o = v.cmd('cat /run/techo5/card/techo5-backup/*.sha256; df -k /run; cat /sys/block/mmcblk*/mmcblk*/ro | tr -d "\\n"'); print(o)
    v.aus(); ok('backup schreibt nichts auf die eMMC', anders('emmc.orig', 'e.img') == [] and lies('emmc.orig', MAINA, 1 << 17) == lies('e.img', MAINA, 1 << 17))
    v = rettung('e.img', 's.img')
    r, o = v.cmd('echo nein | techo5-install install', 200); ok('install ohne Bestätigung', r != 0 and 'nothing written' in o, o)
    r, o = v.cmd('echo install | techo5-install install', 1800); ok('install', r == 0 and 'Done.' in o, o); print(o)
    r, o = v.cmd('for i in /sys/class/block/*; do echo "${i##*/} $(cat $i/ro)"; done | grep -vE "loop|ram"'); print(o); v.aus()
    a = anders('emmc.orig', 'e.img'); ok(f'außer main-A nur ein Sektor geändert: {a}', a == [merkersektor(None)])
    open('marker.neu', 'wb').write(lies('e.img', a[0])); print(lies('e.img', a[0])[16:80])
    kopie('e.img', 'emmc.inst')

def t_start():
    "Start von main-A ohne Karte, undo (nach weg)"
    kopie('emmc.inst', 'e2.img'); kopie('sd.orig', 's2.img')
    v = VM('e2.img', None, 'techo5.disk=main-A'); o = v.wait(r'switching into slot a.*\n', 120); ok('ohne Karte startet Slot a', True)
    v.wait(r'/ ?# ', 120); time.sleep(40); print(v.cmd('cat /run/techo5/stock; grep -E " /(data|store) " /proc/mounts; dmesg | grep techo5-doppler')[1]); v.p.kill(); v.p.wait()
    # Amazons U-Boot schreibt den Merker beim Start neu und legt hinter dem Text Speicherreste ab
    S = merkersektor(None); rest = os.urandom(512 - 76)
    kopie('emmc.inst', 'e2.img'); schreib('e2.img', S, lies('e2.img', S)[:76] + rest); v = rettung('e2.img', 's2.img'); r, o = v.cmd('techo5-install undo', 200); v.aus(); ok('undo', r == 0, o)
    ok('nach undo nur der Speicherrest im Merkersektor anders', anders('emmc.orig', 'e2.img') == [S] and lies('e2.img', S) == lies('emmc.orig', S)[:76] + rest)

RC = '''#!/bin/sh
ip link set eth0 down; ip link set eth0 name wlan0; ip link set wlan0 up; ip addr add 10.0.2.15/24 dev wlan0; iptables -F INPUT; iptables -P INPUT ACCEPT
'''
def t_update():
    "Update über SSH in den anderen Slot (nach weg), Wegwerfschlüssel, wlan0 ist virtio"
    kopie('emmc.inst', 'u.img')
    for f in ('k', 'k.pub'):
        if os.path.exists(f): os.unlink(f)
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'qemu', '-f', 'k'], check=True)
    v = VM('u.img', None, 'techo5.disk=main-A', netz=True); v.wait(r'switching into slot a', 120); time.sleep(60); v.b = b''
    for z in RC.strip().split('\n'): v.cmd("echo '%s' >> /data/techo5-linux/rc.local" % z)
    v.cmd('chmod 755 /data/techo5-linux/rc.local; mkdir -p /data/misc/echolocal/ssh; echo "%s" > /data/misc/echolocal/ssh/authorized_keys; chmod 600 /data/misc/echolocal/ssh/authorized_keys' % open('k.pub').read().strip())
    # Schalter SSH ein, wie aus Home Assistant; ohne ihn beendet der Daemon jeden SSH-Server
    print(v.cmd("""touch /run/techo5/hold; killall echod; while pidof echod > /dev/null; do sleep 1; done; sed -i 's/"ssh": false/"ssh": true/' /data/misc/echolocal/state.json; rm /run/techo5/hold; grep '"ssh"' /data/misc/echolocal/state.json; slotctl status""")[1])
    r, o = v.cmd('/data/techo5-linux/rc.local; pidof dropbear || dropbear -R -s -p 22 -P /run/dropbear.pid; sleep 1; pidof dropbear; ip addr show wlan0; cat /proc/sys/kernel/sysrq', 60); print(o)
    e = dict(os.environ, KEY=os.path.abspath('k'), PORT='2222', SSHOPT='-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR')
    # der Daemon startet SSH nur mit seinem Schalter: hier übernimmt das rc.local
    v.cmd('echo "dropbear -R -s -p 22 -P /run/dropbear.pid" >> /data/techo5-linux/rc.local')
    import threading; stop = []
    def lesen():
        while not stop:
            if select.select([v.p.stdout], [], [], 1)[0]: d = os.read(v.p.stdout.fileno(), 65536); v.log.write(d); v.log.flush()
    t = threading.Thread(target=lesen, daemon=True); t.start()
    r = subprocess.run([H + '/../../tools/update-wlan.sh', '127.0.0.1'], env=e, capture_output=True, text=True); stop.append(1); t.join()
    print(r.stdout, r.stderr[-800:]); ok('Update über SSH', r.returncode == 0 and 'Slot b ist good' in r.stdout); v.p.kill(); v.p.wait()

def t_rueckfall():
    "Slot b auf Probe ohne WLAN: nach zwei Versuchen wieder Slot a, dort SSH ohne Zutun des Daemons (rund 12 min)"
    kopie('emmc.inst', 'r.img'); v = VM('r.img', None, 'techo5.disk=main-A', netz=True); v.wait(r'switching into slot a', 120); time.sleep(60); v.b = b''
    v.cmd('''touch /run/techo5/hold; killall echod; while pidof echod > /dev/null; do sleep 1; done; sed -i 's/"ssh": false/"ssh": true/' /data/misc/echolocal/state.json
mkdir -p /data/misc/echolocal/ssh; echo "%s" > /data/misc/echolocal/ssh/authorized_keys; echo "trial 2" > /store/techo5/slots/b.state; echo b > /store/techo5/active; sync''' % open('k.pub').read().strip())
    v.p.stdin.write(b'reboot\n'); v.p.stdin.flush()
    for n in (1, 2): v.wait(r'switching into slot b', 400); print(f'      Versuch {n} mit Slot b')
    v.wait(r'switching into slot a', 400); ok('Rückfall auf Slot a nach zwei Versuchen', True); time.sleep(260); v.b = b''
    r, o = v.cmd('cat /store/techo5/slots/b.state; pidof dropbear && echo SSH-LAEUFT; dmesg | grep "techo5-doppler boot" | tail -3'); ok('Slot b ist bad, SSH läuft', '\nbad' in o and '\nSSH-LAEUFT' in o, o); print(o); v.p.kill(); v.p.wait()

initrd(); open('test.log', 'wb').close()
for n, f in list(globals().items()):
    if n.startswith('t_') and (len(sys.argv) < 2 or n[2:] in sys.argv[1:]): print('==', f.__doc__); f()
