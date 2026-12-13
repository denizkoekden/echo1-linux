#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""klangkette.py <rawVolume> [weitere ...] [--spielt]: Klangkorrektur des DSP je Lautstärkewert, akustisch gemessen.
Spielt ein Vieltonsignal in vier Pegelstufen direkt in die Warteschlange des DSP und nimmt mit den Mikrofonen des Echo auf (16 kHz).
Angezeigt: Pegel je Ton, um Eingang und DAC-Stufe (0,5 dB je Wert) bereinigt. Unterschiede zwischen den Läufen macht also der DSP oder der DRC.
Amazons Mitschnitt „Reference“ greift vor der Klangkorrektur ab und taugt dafür nicht.
echod steht so lange still (SIGSTOP). --spielt meldet dem DSP laufende Musik (AudioPlayerStateChanged)."""
import math, os, socket, struct, subprocess, sys, threading, wave
import numpy as np
hier = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(hier, ".."))
from sende import send, since, size, wait

MAC = os.environ.get("MAC_IP") or subprocess.run(["ipconfig", "getifaddr", "en0"], capture_output=True, text=True).stdout.strip()
FS, SEK, STUFEN = 48000, 0.9, tuple(map(int, os.environ.get("PEGEL", "-45 -33 -21 -12").split()))
BB = "/usr/lib/techo5/doppler/busybox"
toene = [round(40 * (7600 / 40) ** (i / 24)) for i in range(25)]

def signal():
    r = np.random.default_rng(1); n = int(FS * SEK); t = np.arange(n) / FS
    x = sum(np.sin(2 * np.pi * f * t + p) for f, p in zip(toene, r.uniform(0, 2 * np.pi, len(toene))))
    x /= np.sqrt(np.mean(x ** 2))
    f = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / 480)
    return np.concatenate([np.clip(x * f * 10 ** (d / 20), -.999, .999) for d in STUFEN])

def hin(daten, port):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("", port)); s.listen(1); s.settimeout(60)
    c, _ = s.accept(); c.sendall(daten); c.shutdown(socket.SHUT_WR); c.close(); s.close()

def her(port, aus):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("", port)); s.listen(1); s.settimeout(90)
    c, _ = s.accept(); b = b""
    while d := c.recv(65536): b += d
    aus.append(b); s.close()

def lauf(cmd, sek=60):
    p = size(); send(cmd + "; echo FERTIG=$((0))")
    if not wait(p, r"^FERTIG=[0-9]", sek): sys.exit("Zeitlimit: " + since(p)[-400:])
    return since(p)

def amp(x, f, fs=FS):
    n = len(x); w = np.hanning(n); return abs(np.sum(x * w * np.exp(-2j * np.pi * f * np.arange(n) / fs))) * 4 / n

if __name__ == "__main__":
    werte = [int(a) for a in sys.argv[1:] if a.isdigit()]; spielt = "--spielt" in sys.argv
    x = signal(); pcm = np.repeat((x * 32767).astype("<i2"), 2).tobytes()
    t = threading.Thread(target=hin, args=(pcm, 8771)); t.start()
    lauf(f"{BB} nc {MAC} 8771 < /dev/null > /run/klang.raw; ls -l /run/klang.raw"); t.join()
    DAC = "; ".join(f"{BB} i2cset -y -f 2 0x18 {r} $(($1 - 127 & 255))" for r in ("0x41", "0x42"))  # auch über 0 dB
    skript = f"""#!/bin/sh
L() {{ env -i PATH=/usr/local/bin:/usr/bin:/bin /bin/busybox.static chroot /stock "$@"; }}
E=$(pidof echod); kill -STOP $E; trap 'kill -CONT $E' EXIT
[ "$2" = 1 ] && L lipc-send-event com.doppler.player AudioPlayerStateChanged -i 1
L lipc-set-prop com.doppler.audio rawVolume $1; {DAC}; sleep 1
L lipc-set-prop com.doppler.audio capture 4000
L shmq_tool -m 3 -S /QSpeakerIn.shm -w 4608 -i /proc/self/fd/0 < /run/klang.raw > /dev/null 2>&1
sleep 3
[ "$2" = 1 ] && L lipc-send-event com.doppler.player AudioPlayerStateChanged -i 0
L lipc-set-prop com.doppler.audio rawVolume 115
"""
    t = threading.Thread(target=hin, args=(skript.encode(), 8773)); t.start()
    lauf(f"{BB} nc {MAC} 8773 < /dev/null > /run/klang.sh"); t.join()
    for v in werte:
        lauf(f"sh /run/klang.sh {v} {int(spielt)}")
        aus = []; t = threading.Thread(target=her, args=(8772, aus)); t.start()
        lauf(f"{BB} nc {MAC} 8772 < /stock/var/volatile/tmp/rawCaptureMics.wav"); t.join(5)
        ziel = os.environ.get("ORDNER", "/tmp") + f"/mik-{v}{'-m' if spielt else ''}.wav"; open(ziel, "wb").write(aus[0])
        w = wave.open(ziel); c = w.getnchannels(); fs = w.getframerate()
        y = np.frombuffer(w.readframes(10 ** 8), "<i2").reshape(-1, c)[:, :7] / 32768
        print(f"== rawVolume {v}{' Musik' if spielt else ''}: {fs} Hz, {c} Kanäle, {len(y) / fs:.2f} s, Spitze {abs(y).max():.3f}")
        e = y[:, 0]; h = x[::FS // fs]; k = 1 << 18; n = int(SEK * fs)
        lag = int(np.argmax(np.abs(np.fft.irfft(np.fft.rfft(e, k) * np.conj(np.fft.rfft(h, k))))))
        ruhe = [np.mean([amp(y[:max(lag - 100, 400), m], f, fs) ** 2 for m in range(7)]) ** .5 for f in toene]
        print("   Versatz", lag, "\n   Hz   " + " ".join(f"{f:6d}" for f in toene))
        for i, d in enumerate(STUFEN):
            a = i * n + n // 5 + lag; b = min((i + 1) * n - n // 20 + lag, len(e))
            if b - a < n // 4: print(f"   {d:4d}  (außerhalb)"); continue
            z = []
            for f, r in zip(toene, ruhe):
                p = np.mean([amp(y[a:b, m], f, fs) ** 2 for m in range(7)]) ** .5
                z.append("     ." if p < 2 * r else f"{20 * math.log10(p / amp(x[int(i * SEK * FS) + 9600:int((i + 1) * SEK * FS) - 2400], f)) - (v - 127) / 2:6.1f}")
            print(f"   {d:4d} " + " ".join(z))
    lauf("rm -f /run/klang.raw /run/klang.sh")
