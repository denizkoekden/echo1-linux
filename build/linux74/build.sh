#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
set -eo pipefail
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
R=/src/rootfs
cd /src/busybox-1.37.0
if [ ! -d /src/bb ]; then
  make defconfig >/dev/null
  sed -i 's/^CONFIG_TC=y/# CONFIG_TC is not set/; s/^CONFIG_SHA1_HWACCEL=y/# CONFIG_SHA1_HWACCEL is not set/; s/^CONFIG_SHA256_HWACCEL=y/# CONFIG_SHA256_HWACCEL is not set/; s/^# CONFIG_STATIC is not set/CONFIG_STATIC=y/' .config
  (yes "" || true) | make oldconfig >/dev/null
  make -j4
  make CONFIG_PREFIX=/src/bb install >/dev/null
fi
rm -rf $R; cp -a /src/bb $R; rm -f $R/linuxrc
mkdir -p $R/{proc,sys,dev,tmp,run,root,mnt/sd,mnt/emmc,etc}
install -m755 /in/init $R/init
install -m755 /in/emmc-backup.sh $R/usr/sbin/emmc-backup
cat > /src/initramfs.list <<L
nod /dev/console 0600 0 0 c 5 1
nod /dev/null 0666 0 0 c 1 3
L
cd /src/linux-7.4-rc6
T=arch/arm/boot/dts/ti/omap
sed -i '/omap3-echo-[a-z0-9]*\.dtb/d' $T/Makefile
DTB=
for f in /in74/dts/*.dts; do
  n=$(basename $f .dts); cp $f $T/; DTB="$DTB ti/omap/$n.dtb"
  sed -i "s/^\(\s*\)omap3-echo.dtb/\1$n.dtb \\\\\n&/" $T/Makefile
done
python3 /in74/patches/ht.py; python3 /in74/patches/mac.py; python3 /in74/patches/ap.py
make omap2plus_defconfig >/dev/null
bash /in74/config.sh
make olddefconfig >/dev/null
make -j4 zImage $DTB
make modules_prepare
make -j4 drivers/net/wireless/ath/ath6kl/ath6kl_core.ko drivers/net/wireless/ath/ath6kl/ath6kl_sdio.ko
cp drivers/net/wireless/ath/ath6kl/*.ko /out/
D=arch/arm/boot
cp $D/zImage /out/ZIMAGE
for f in /in74/dts/*.dts; do
  n=$(basename $f .dts); cp $D/dts/ti/omap/$n.dtb /out/
  cat $D/zImage $D/dts/ti/omap/$n.dtb > /src/zImage-dtb
  mkimage -A arm -O linux -T kernel -C none -a 0x82000000 -e 0x82000000 -n "echo1-${n#omap3-echo-}" -d /src/zImage-dtb /out/UIMG_$(echo ${n#omap3-echo-} | tr a-z A-Z)
done
cp .config /out/config; cp System.map /out/
