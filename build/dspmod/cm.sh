#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# cm.sh: cmemk.ko bauen
set -e
[ -f /in/cmem/Kbuild ] || { rm -rf /tmp/cmem; cp -r /in/cmem /tmp/cmem; echo 'obj-m := cmemk.o' > /tmp/cmem/Kbuild; make -C /src/linux-7.4-rc6 ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- M=/tmp/cmem W=1 modules 2>&1 | grep -v '^make'; cp /tmp/cmem/cmemk.ko /out/; }
arm-linux-gnueabihf-strip -g /out/cmemk.ko; ls -la /out/cmemk.ko
