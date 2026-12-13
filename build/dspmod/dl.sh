#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# dl.sh: dsplinkk bauen (nach dsplink.sh), Fehler gesammelt zeigen
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
make -k -j4 -C /src/linux-7.4-rc6 M=/src/dl modules > /tmp/log 2>&1; echo "Exit $?"
grep -E 'error:|undefined!|Error ' /tmp/log | sed 's#.*/gpp/#gpp/#' | sort | uniq -c | sort -rn | head -${1:-70}; cp /tmp/log /out/dl.log; [ -f /src/dl/dsplinkk.ko ] && arm-linux-gnueabihf-strip -g -o /out/dsplinkk.ko /src/dl/dsplinkk.ko
[ -f /out/dsplinkk.ko ] && [ -f /src/dl/dsplinkk.ko ]
