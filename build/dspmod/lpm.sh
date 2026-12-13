#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# lpm.sh: kleine eigene Module bauen
set -e
bash /in/build.sh lpm_omap3530 stockabi
for m in lpm_omap3530 stockabi; do arm-linux-gnueabihf-strip -g /out/$m.ko; done; ls -la /out/*.ko
