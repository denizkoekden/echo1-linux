#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""uboot-kette.py <u-boot.bin> <uImage>: zweiten U-Boot so verpacken, dass Amazons U-Boot ihn mit bootm startet.
Ladeadresse neben dem laufenden U-Boot (0x80e80000); start.S kopiert sich von dort selbst an seine Adresse."""
import struct, sys, time, zlib
d = open(sys.argv[1], "rb").read(); a = 0x83000000
def hdr(c): return struct.pack(">7I4B32s", 0x27051956, c, int(time.time()), len(d), a, a, zlib.crc32(d), 5, 2, 2, 0, b"techo5-uboot")
open(sys.argv[2], "wb").write(hdr(zlib.crc32(hdr(0))) + d)
