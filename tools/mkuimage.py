#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""uImage-Kopf (64 Byte) für zImage+DTB: mkuimage.py <zImage> <dtb> <kopf> [name]
Auf dem Echo: cat kopf ZIMAGE dtb > UIMG_X"""
import struct, sys, time, zlib
z, d = (open(p, "rb").read() for p in sys.argv[1:3])
name = (sys.argv[4] if len(sys.argv) > 4 else "echo1").encode()[:32]
a = 0x82000000
def hdr(c): return struct.pack(">7I4B32s", 0x27051956, c, int(time.time()), len(z + d), a, a, zlib.crc32(z + d), 5, 2, 2, 0, name)
open(sys.argv[3], "wb").write(hdr(zlib.crc32(hdr(0))))
