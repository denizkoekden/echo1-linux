#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# all.sh: build the U-Boot, the kernel and the DSP's modules from a fresh clone, into build/out.
# It expects the archives listed in SHA256SUMS in build/dl. DOCKER is the docker command, VOLUME the Docker volume
# it unpacks and builds in (about 3 GB). Only the container images and the U-Boot sources come from the network here.
set -eo pipefail
cd "$(dirname "$0")"
D=${DOCKER:-docker}; V=${VOLUME:-echo1-src}; O=$PWD/out
export DOCKER="$D" VOLUME="$V"
run() { $D run --rm --network none -v "$V:/src" "$@"; }

(cd dl && if command -v sha256sum >/dev/null; then sha256sum -c ../SHA256SUMS; else shasum -a 256 -c ../SHA256SUMS; fi)
# A saved image (docker-images/, docker save | gzip) comes first: ubuntu:18.04 and its packages may be gone one day.
for i in uboot linux; do
	$D image inspect echo1-$i >/dev/null 2>&1 && continue
	if [ -f docker-images/echo1-$i.tar.gz ]; then $D load -q -i docker-images/echo1-$i.tar.gz; else $D build -t echo1-$i docker-$i; fi
done
mkdir -p "$O/uboot" "$O/linux74" "$O/dspmod" "$O/doppler"

echo "== U-Boot"
if [ ! -f in/src.tar ]; then
	[ -d u-boot-echo ] || git clone -q https://gitlab.com/AndreRH/u-boot-echo.git
	git -C u-boot-echo archive -o "$PWD/in/src.tar" e1ab9145d5b7f320644a8235980c22603e7a9c7a
fi
$D run --rm --network none -v "$PWD/in:/in:ro" -v "$O/uboot:/out" echo1-uboot bash /in/build.sh > "$O/uboot.log" 2>&1 || { tail -20 "$O/uboot.log"; exit 1; }
# For main-A, Amazon's U-Boot starts ours like a kernel
run -v "$O/uboot:/u" echo1-linux mkimage -A arm -O linux -T kernel -C none -a 0x83000000 -e 0x83000000 -n techo5-uboot -d /u/misto_int1bit/u-boot.bin /u/uImage >/dev/null

echo "== Kernel"
run -v "$PWD/dl:/dl:ro" echo1-linux bash -c 'cd /src; [ -d linux-7.4-rc6 ] || tar -xzf /dl/linux-7.4-rc6.tar.gz; [ -d busybox-1.37.0 ] || tar -xjf /dl/busybox-1.37.0.tar.bz2'
run -v "$PWD/linux:/in:ro" -v "$PWD/linux74:/in74:ro" -v "$O/linux74:/out" echo1-linux bash /in74/build.sh > "$O/linux74.log" 2>&1 || { tail -20 "$O/linux74.log"; exit 1; }

echo "== DSP modules"
run -v "$PWD/dl:/dl:ro" -v "$PWD/dspmod:/in:ro" echo1-linux bash /in/dsplink.sh
for s in dl.sh cm.sh lpm.sh codec.sh alsaleer.sh; do bash dspmod/bau.sh $s; done > "$O/dspmod.log" 2>&1 || { tail -20 "$O/dspmod.log"; exit 1; }

# What techo5-dot's build-dot-rootfs.py takes from its build/doppler
cp "$O"/linux74/ath6kl_{core,sdio}.ko "$O"/dspmod/{cmemk,dsplinkk,lpm_omap3530,stockabi}.ko "$O"/dspmod/{codec,alsaleer.so} "$O/doppler/"
run echo1-linux cat /src/bb/bin/busybox > "$O/doppler/busybox"; chmod 755 "$O"/doppler/{busybox,codec}
echo "== done"; ls -l "$O/doppler" "$O/linux74/ZIMAGE" "$O"/uboot/*/u-boot.bin
