#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# dump.sh <adresse> <worte> : Worte per devmem zeigen
i=0; while [ $i -lt $2 ]; do a=$(( $1 + i * 4 )); [ $(( i % 4 )) = 0 ] && printf '\n%08x:' $a; printf ' %s' $(devmem $a | cut -c3-); i=$((i+1)); done; echo
