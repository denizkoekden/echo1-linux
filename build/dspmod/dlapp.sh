#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# dlapp.sh: DSPLink-Benutzerbibliothek und fwstart statisch bauen. Nach dl.sh aufrufen.
set -e
S=/src/dl; T=/in2
D=$(grep -oE '^ccflags-y.*|^\s-[DI][^ ]+.*' $S/Kbuild | grep -oE '\-D[^ \\]+(="[^"]*")?' | grep -v TRACE_KERNEL | sort -u | tr '\n' ' ')
I=$(grep -oE '\-I\$\(src\)[^ \\]+' $S/Kbuild | sed "s#\$(src)#$S#" | tr '\n' ' ')
# 64-Bit-off_t: Zeiger nicht vorzeichenbehaftet erweitern; danach: Fehlerstellen der Bibliothek melden (DSPLINK_DIAG=1)
mkdir -p /tmp/api && cp -r $S/gpp/src/api/. /tmp/api/
grep -rl '(off_t) physicalAddr' /tmp/api | xargs sed -i 's/(off_t) physicalAddr/(off_t) (unsigned long) physicalAddr/'
grep -rlE '^#define SET_FAILURE_REASON *$' /tmp/api | xargs sed -i 's|^#define SET_FAILURE_REASON *$|#define SET_FAILURE_REASON (getenv("DSPLINK_DIAG") ? fprintf(stderr, "diag %s:%d 0x%lx errno %d\\n", __func__, __LINE__, (unsigned long)status, errno) : 0)|'
Q="$(ls /tmp/api/*.c /tmp/api/Linux/*.c) $S/config/all/CFG_ARM.c $S/config/all/CFG_Linux.c"
Q="$Q $(ls $S/config/all/CFG_common.c $S/gpp/src/gen/gen_utils_usr.c 2>/dev/null || true)"
echo "D: $D"
arm-linux-gnueabihf-gcc -Os -static -std=gnu11 -w -include stdio.h -include stdlib.h -include errno.h -fcommon -DTRACE_USER $D $I -o /out/fwstart $Q $T/CFG_ECHO.c $T/fwstart.c -lpthread 2>&1 | grep -E 'error|undefined' | sort | uniq -c | head -40
arm-linux-gnueabihf-strip /out/fwstart; ls -l /out/fwstart
