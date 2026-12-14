#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# dsplink.sh: TIs DSPLink aus /dl nach /src/dl entpacken, fuer den OMAP3530 einstellen und auf Linux 7.4 umbauen
set -eo pipefail
W=/src/dsplink-neu; rm -rf $W /src/dl; mkdir $W; cd $W
tar -xzf /dl/dsplink_linux_1_65_01_06.tar.gz --strip-components=1 dsplink_linux_1_65_01_06/dsplink
export DSPLINK=$W/dsplink; cd dsplink
# Perl ab 5.22 kennt defined(%hash) nicht mehr
sed -i 's/defined (%fs)/(%fs)/' config/bin/dsplinkcfg.pl
(cd config/bin && perl dsplinkcfg.pl --platform=OMAP3530 --nodsp=1 --dspcfg_0=OMAP3530SHMEM --dspos_0=DSPBIOS5XX --gppos=OMAPLSP --comps=ponslrmc | tail -3)
cp /in/drv_user.inc gpp/src/pmgr/Linux/2.6.18/
python3 /in/mkkbuild.py; python3 /in/port74.py
mkdir /src/dl; cp -r Kbuild config gpp /src/dl/; cd /; rm -rf $W
