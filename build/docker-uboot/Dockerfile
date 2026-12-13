# SPDX-License-Identifier: GPL-2.0-only
FROM ubuntu:18.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends build-essential gcc-7-arm-linux-gnueabihf binutils-arm-linux-gnueabihf bc file perl && rm -rf /var/lib/apt/lists/*
ENV CROSS_COMPILE=arm-linux-gnueabihf-
