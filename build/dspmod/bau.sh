#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bau.sh <skript>: Bauskript aus build/dspmod im Container starten
cd "$(dirname "$0")/../.." && exec ${DOCKER:-docker} run --rm --network none -v "${VOLUME:-echo1-src}:/src" -v "$PWD/build/dspmod:/in:ro" -v "$PWD/build/dsptest:/in2:ro" -v "$PWD/build/chroot:/in3:ro" -v "$PWD/build/out/dspmod:/out" echo1-linux bash "/in/$1"
