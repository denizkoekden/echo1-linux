#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
set -eo pipefail
mkdir /w && cd /w && tar xf /in/src.tar
patch -p1 < /in/u-boot-sd-1bit.patch
for v in sd sd1bit int1bit; do
  make O=/w/out_$v misto_${v}_defconfig
  make -j4 O=/w/out_$v HOSTCC=gcc
  mkdir -p /out/misto_$v
  cp /w/out_$v/u-boot.bin /w/out_$v/u-boot.map /w/out_$v/System.map /out/misto_$v/
done
