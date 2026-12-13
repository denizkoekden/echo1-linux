#!/bin/bash
# bau.sh <skript>: Bauskript aus build/dspmod im Container starten
cd "$(dirname "$0")/../.." && exec docker --context colima run --rm --network none -v echo1-src:/src -v "$PWD/build/dspmod:/in:ro" -v "$PWD/build/dsptest:/in2:ro" -v "$PWD/build/chroot:/in3:ro" -v "$PWD/build/out/dspmod:/out" echo1-linux bash "/in/$1"
