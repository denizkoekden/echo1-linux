#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# alsaleer.sh: libasound-Platzhalter bauen (Amazons Userland ist softfp, ohne libc linken)
set -e
arm-linux-gnueabihf-gcc -marm -mfloat-abi=softfp -O2 -Wall -fPIC -fno-stack-protector -fno-builtin -shared -nostdlib -fvisibility=hidden \
	-Wl,--hash-style=both -o /out/alsaleer.so /in3/alsaleer.c
arm-linux-gnueabihf-readelf -h /out/alsaleer.so | grep Flags; arm-linux-gnueabihf-nm -D /out/alsaleer.so | grep ' U '
