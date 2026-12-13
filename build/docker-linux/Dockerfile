# SPDX-License-Identifier: GPL-2.0-only
FROM debian:trixie
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends build-essential gcc-arm-linux-gnueabihf libc6-dev-armhf-cross bc bison flex libssl-dev libelf-dev libncurses-dev python3 perl cpio kmod xz-utils bzip2 file rsync u-boot-tools device-tree-compiler ca-certificates && rm -rf /var/lib/apt/lists/*
ENV ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
