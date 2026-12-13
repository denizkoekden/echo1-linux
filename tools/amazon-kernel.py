#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""amazon-kernel.py: am Prompt 'uboot >' Amazons Kernel mit reiner Shell starten (main-B als ext2, nur lesend, Neustart bei Fehlern)."""
import sys
from sende import send, since, size, wait


def c(l, pat, t):
    p = size()
    send(l)
    ok = wait(p, pat, t)
    return ok, since(p)


ARGS = "console=ttyO0,115200n8 root=/dev/mmcblk1p7 ro rootfstype=ext2 rootdelay=5 panic=10 mem=200M@0x80000000 mpurate=1000 init=/bin/sh"
c("", r"uboot > ", 5)
c("setenv bootargs " + ARGS, r"uboot > $", 8)
if ARGS not in c("printenv bootargs", r"bootargs=.*\n", 8)[1]:
    sys.exit("bootargs stimmen nicht")
if not c("ext4load mmc 1:7 0x82000000 /boot/uImage", r"bytes read", 20)[0]:
    sys.exit("Kernel nicht geladen")
ok, o = c("bootm 0x82000000", r"(sh-[0-9.]+[#$]|/ #|Kernel panic)", 60)
print(o[-900:])
