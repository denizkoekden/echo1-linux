#!/bin/bash
# dl.sh: dsplinkk bauen, Fehler gesammelt zeigen
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
mkdir -p /src/dl && cp -ru /in/dsplink/. /src/dl/
make -k -j4 -C /src/linux-7.4-rc6 M=/src/dl modules > /tmp/log 2>&1; echo "Exit $?"
grep -E 'error:|undefined!|Error ' /tmp/log | sed 's#.*/gpp/#gpp/#' | sort | uniq -c | sort -rn | head -${1:-70}; cp /tmp/log /out/dl.log; [ -f /src/dl/dsplinkk.ko ] && arm-linux-gnueabihf-strip -g -o /out/dsplinkk.ko /src/dl/dsplinkk.ko
