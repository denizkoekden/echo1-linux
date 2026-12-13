#!/bin/bash
# codec.sh: Codec-Einrichtung bauen (statisch)
set -e
arm-linux-gnueabihf-gcc -static -O2 -Wall -Wextra -s -o /out/codec /in2/codec.c && ls -la /out/codec
