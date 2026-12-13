#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# build.sh <modul...>: Out-of-tree-Module gegen den 7.4-Baum bauen
set -eo pipefail
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
for m; do rm -rf /tmp/$m; cp -r /in/$m /tmp/$m; make -C /src/linux-7.4-rc6 M=/tmp/$m W=1 modules 2>&1 | grep -vE '^make'; cp /tmp/$m/*.ko /out/; done
