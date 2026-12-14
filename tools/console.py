#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Serielle Konsole: loggt, stoppt den Autoboot des eigenen U-Boot, sendet Zeilen aus einer Datei.

Zeilen mit ! sind Befehle an die Konsole selbst:
  !put <lokal> <ziel auf dem Echo> [baud]   Datei per XMODEM-1K senden, SHA-256 vergleichen
  !lade <lokal> <adresse> [baud]            am U-Boot-Prompt: Datei per loady (YMODEM) ins RAM
  !sysrq <taste>                            Break + Taste, z. B. b = Neustart
"""
import array, fcntl, hashlib, os, re, select, shlex, sys, termios, time

OWN = re.compile(rb"U-Boot 2010\.06[^\r\n]*\((?!Oct 02 2016|Jun 04 2018)")
IOSSIOSPEED = 0x80085402


def baud(fd, n):
    termios.tcdrain(fd)
    if n in (115200, 230400):  # Normraten über termios, der Rückweg per IOSSIOSPEED kam am Echo nicht an
        t = termios.tcgetattr(fd)
        t[4] = t[5] = getattr(termios, f"B{n}")
        termios.tcsetattr(fd, termios.TCSANOW, t)
        return
    fcntl.ioctl(fd, IOSSIOSPEED, array.array("L", [n]))


def openport(dev):
    fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[0] = a[1] = a[3] = 0
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[4] = a[5] = termios.B115200
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


def write(fd, b):
    while b:
        select.select([], [fd], [], 1)
        try:
            b = b[os.write(fd, b):]
        except BlockingIOError:
            pass


def typ(fd, line):
    for ch in line + b"\r":
        write(fd, bytes([ch]))
        time.sleep(0.003)


def read(fd, t):
    return os.read(fd, 4096) if select.select([fd], [], [], t)[0] else b""


def until(fd, log, pat, t):
    end, buf = time.time() + t, b""
    while time.time() < end:
        d = read(fd, 0.1)
        log.write(d)
        buf += d
        m = re.search(pat, buf)
        if m:
            return m
    return None


CRC = []
for i in range(256):
    c = i << 8
    for _ in range(8):
        c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    CRC.append(c)


def crc16(b):
    c = 0
    for x in b:
        c = (c << 8 & 0xFFFF) ^ CRC[c >> 8 ^ x]
    return c


def answer(fd, want, t):
    end = time.time() + t
    while time.time() < end:
        for x in read(fd, 0.05):
            if x in want:
                return x
    return None


def xmodem(fd, data):
    if answer(fd, b"C", 20) is None:
        return "Empfänger meldet sich nicht"
    retries = 0
    for n, off in enumerate(range(0, len(data), 1024), 1):
        blk = data[off:off + 1024].ljust(1024, b"\x1a")
        pkt = bytes([2, n & 255, 255 - (n & 255)]) + blk + crc16(blk).to_bytes(2, "big")
        for _ in range(12):
            write(fd, pkt)
            if answer(fd, b"\x06\x15", 3) == 6:
                break
            retries += 1
        else:
            write(fd, b"\x18" * 5)
            return f"Abbruch bei Block {n}"
    for _ in range(5):
        write(fd, b"\x04")
        if answer(fd, b"\x06", 3):
            return retries
    return "EOT nicht bestätigt"


def put(fd, log, src, dst, rate=921600):
    def say(s):
        log.write(f"\r\n[put] {s}\r\n".encode())
    rate = int(rate)
    data = open(src, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    q = shlex.quote(dst)
    say(f"{src} -> {dst}, {len(data)} Bytes, {rate} Baud")
    typ(fd, f"dmesg -n 1; stty speed {rate} >/dev/null; sleep 1; rx /tmp/.rx; stty speed 115200 >/dev/null; echo RX-$?-ENDE".encode())
    time.sleep(0.5)
    read(fd, 0)
    t = time.time()
    try:
        baud(fd, rate)
        r = xmodem(fd, data)
    finally:
        time.sleep(0.3)
        baud(fd, 115200)
    if isinstance(r, str):
        time.sleep(2)
        return say(f"FEHLER {r}")
    dt = time.time() - t
    typ(fd, b"")
    typ(fd, f"head -c {len(data)} /tmp/.rx > {q}; rm -f /tmp/.rx; sync; sha256sum {q}".encode())
    ok = until(fd, log, sha.encode(), 60)
    say(f"{'OK' if ok else 'FEHLER Prüfsumme'} {dt:.1f} s, {len(data) / dt / 1000:.0f} kB/s, {r} Wiederholungen")


def lade(fd, log, src, addr, rate=115200):  # 230400 überträgt richtig, kommt aber nicht sauber an den Prompt zurück
    def say(s):
        log.write(f"\r\n[lade] {s}\r\n".encode())
    rate = int(rate)
    data = open(src, "rb").read()
    say(f"{src} -> {addr}, {len(data)} Bytes, {rate} Baud")
    typ(fd, f"loady {addr} {rate}".encode())
    if rate != 115200:
        if not until(fd, log, rb"press ENTER", 5):
            return say("FEHLER loady antwortet nicht")
        time.sleep(0.2)
        baud(fd, rate)
        write(fd, b"\r")

    def paket(n, blk):
        b = bytes([1 if len(blk) == 128 else 2, n & 255, 255 - (n & 255)]) + blk + crc16(blk).to_bytes(2, "big")
        for _ in range(12):
            write(fd, b)
            if answer(fd, b"\x06\x15", 3) == 6:
                return True
        return False
    t = time.time()
    ok = answer(fd, b"C", 20) is not None
    ok = ok and paket(0, (os.path.basename(src).encode() + b"\0" + str(len(data)).encode()).ljust(128, b"\0"))
    if ok:
        answer(fd, b"C", 0.3)  # dieser U-Boot schickt nach dem Kopf kein zweites C
    for n, off in enumerate(range(0, len(data) if ok else 0, 1024), 1):
        if not paket(n, data[off:off + 1024].ljust(1024, b"\x1a")):
            ok = False
            write(fd, b"\x18" * 5)
            break
    for _ in range(3):
        if not ok:
            break
        write(fd, b"\x04")
        if answer(fd, b"\x06", 2):
            break
    if ok and answer(fd, b"C", 1):
        paket(0, bytes(128))
    dt = time.time() - t
    # Danach verwirft loady noch Eingaben und wartet bei eigener Baudrate auf ESC; seine Meldungen dazu sind unlesbar
    time.sleep(1)
    baud(fd, 115200)
    for _ in range(12):
        if until(fd, log, b"uboot > ", 1):
            break
        if rate != 115200:
            write(fd, b"\x1b")
    # Prüfsumme im RAM des Echo gegen die Datei
    import zlib
    typ(fd, f"crc32 {addr} {len(data):x}".encode())
    gut = until(fd, log, b"==> %08x" % zlib.crc32(data), 20)
    say(f"{'OK' if gut else 'FEHLER Prüfsumme'} {dt:.1f} s, {len(data) / dt / 1000:.1f} kB/s")


def command(fd, log, line):
    a = shlex.split(line.decode())
    if a[0] == "!put":
        put(fd, log, *a[1:])
    elif a[0] == "!lade":
        lade(fd, log, *a[1:])
    elif a[0] == "!sysrq":
        # tcsendbreak kommt am Echo nicht an: Nullbyte mit 19200 Baud = Break bei 115200
        termios.tcdrain(fd)
        baud(fd, 19200)
        write(fd, b"\0")
        termios.tcdrain(fd)
        time.sleep(0.05)
        baud(fd, 115200)
        time.sleep(0.1)
        write(fd, a[1].encode())
    else:
        log.write(b"\r\n[konsole] unbekannt: " + line + b"\r\n")


def main():
    dev, logname, cmds = sys.argv[1:4]
    open(cmds, "a").close()
    pos = os.path.getsize(cmds)
    with open(logname, "ab", buffering=0) as log:
        while True:
            try:
                fd = openport(dev)
            except OSError:
                time.sleep(0.5)
                continue
            tail, stop_until, last = b"", 0.0, 0.0
            try:
                while True:
                    d = read(fd, 0.05)
                    if d:
                        log.write(d)
                        tail += d  # erst suchen, dann kürzen: nach einem Befehl kommt viel auf einmal
                        if OWN.search(tail) and not os.path.exists(os.path.join(os.path.dirname(cmds), ".autostart")):
                            stop_until, tail = time.time() + 12, b""
                        if b"uboot > " in tail:
                            stop_until = 0
                        tail = tail[-400:]
                    now = time.time()
                    if now < stop_until and now - last > 0.2:
                        write(fd, b" ")
                        last = now
                    if os.path.getsize(cmds) > pos:
                        with open(cmds, "rb") as f:
                            f.seek(pos)
                            new = f.read()
                        pos += len(new)
                        for line in new.splitlines():
                            if line.startswith(b"!"):
                                try:
                                    command(fd, log, line)
                                except (ValueError, TypeError, IndexError, FileNotFoundError) as e:
                                    log.write(f"\r\n[konsole] {e!r}\r\n".encode())
                            else:
                                typ(fd, line)
                                time.sleep(0.5)
            except OSError:
                try:
                    os.close(fd)
                except OSError:
                    pass
                time.sleep(0.5)


if __name__ == "__main__":
    main()
