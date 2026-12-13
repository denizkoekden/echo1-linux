#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""leerlauftest.py <c|n|v|p|jetzt> [sekunden=330] [gesperrte Zustände, z. B. 3,4,5,6]
Variante per /kit/go starten (jetzt = laufenden Kernel nehmen), cpuidle-Zustände sperren, ohne Konsolenverkehr warten,
dann prüfen, ob Befehle noch laufen. Endet beim ersten Oops. Watchdog: Leerlauf + 120 s, danach wieder aus.
Bei einem Fehler: SysRq h/w/p, dann SysRq b, sonst auf den Watchdog-Reset warten."""
import sys, time
from sende import send, since, size, wait

UBOOT = r"^uboot >|U-Boot 2010\.06.*\((Oct 02 2016|Jun 04 2018)"
BAD = r"Oops|Unable to handle|Segmentation|BUG:|Kernel panic|Unhandled|undefined instruction|X-Loader"
WDOFF = 'P=$(pidof watchdog) && kill $P; sleep 1'
S = "/sys/devices/system/cpu/cpu0/cpuidle"
IDLE = f'for s in {S}/state*; do echo "${{s##*/}} $(cat $s/desc) aus=$(cat $s/disable) n=$(cat $s/usage) us=$(cat $s/time)"; done'
Q = f'cat /proc/cmdline; uptime; id; {IDLE}; grep -E "^(mpu|core|per|neon)_pwrdm" /sys/kernel/debug/pm_debug/count; dmesg | grep -iE "vrtc|segf|unhandled|Oops|BUG:" | tail -8; echo FER""TIG'

v, idle = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 330
aus = sys.argv[3].split(",") if len(sys.argv) > 3 else []


def run(line, pat="^FERTIG", t=25):
    p = size()
    send(line)
    return wait(p, pat, t), since(p)


if v != "jetzt":
    ok, o = run(f"{WDOFF}; /kit/go {v}", "=== READY ===", 100)
    if not ok:
        sys.exit(f"{v}: kein READY\n{o[-1500:]}")
    time.sleep(3)
dis = "".join(f"echo 1 > {S}/state{i}/disable; " for i in aus)
print(run(f'{WDOFF}; {dis}{IDLE}; [ -e /dev/watchdog ] && watchdog -T {idle + 120} -t 100000 /dev/watchdog && sleep 1 && pidof watchdog '
          '&& echo WD""AN; echo FER""TIG')[1][-1500:], flush=True)
p, t0 = size(), time.time()
bad = wait(p, BAD, idle)
dt = time.time() - t0
print(f"=== {v} gesperrt={aus}: {dt:.0f} s Ruhe, Ausgabe dabei:\n{since(p)[:2500]}", flush=True)
ok = False
if not bad:
    ok, o = run(Q)
    print(o[-2600:])
    ok = ok and "Segmentation" not in o and "uid=0" in o
print("###", v, aus, "STABIL" if ok else f"FEHLER nach {dt:.0f} s", flush=True)
if ok:
    send(WDOFF)
    time.sleep(3)
    sys.exit(0)
alive = False
for k in "hwp":
    p = size()
    send(f"!sysrq {k}")
    time.sleep(6)
    print(f"--- SysRq {k}:\n{since(p)[-1500:]}", flush=True)
    alive = alive or "sysrq: HELP" in since(p)
p = size()
how = "SysRq b" if alive else "Watchdog"
if alive:
    send("!sysrq b")
hit = wait(p, UBOOT, 25) if alive else False
if not hit:
    how, hit = "Watchdog", wait(p, UBOOT, max(0, t0 + idle + 210 - time.time()))
print(f"--- Neustart: {how if hit else 'NEIN'}, {time.time() - t0:.0f} s nach Beginn\n{since(p)[-700:]}")
sys.exit(1)
