#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# libnl + wpa_supplicant statisch fuer den Echo
set -eo pipefail
X=arm-linux-gnueabihf; P=/src/nl; export CC=$X-gcc
cd /src
if [ ! -f $P/lib/libnl-genl-3.a ]; then
  rm -rf libnl-3.11.0; tar -xzf /dl/libnl-3.11.0.tar.gz; cd libnl-3.11.0
  ./configure --host=$X --prefix=$P --enable-static --disable-shared --disable-cli --disable-pthreads CFLAGS="-Os -D_GNU_SOURCE -include time.h" >/dev/null
  make -j4 >/dev/null; make install >/dev/null; cd ..
fi
rm -rf wpa_supplicant-2.11; tar -xzf /dl/wpa_supplicant-2.11.tar.gz; cd wpa_supplicant-2.11/wpa_supplicant
cat > .config <<C
CONFIG_DRIVER_NL80211=y
CONFIG_LIBNL32=y
CONFIG_CTRL_IFACE=y
CONFIG_BACKEND=file
CONFIG_AP=y
CONFIG_TLS=internal
CONFIG_INTERNAL_LIBTOMMATH=y
CFLAGS += -Os -I$P/include/libnl3
LIBS += -L$P/lib
LDFLAGS += -static
C
export PKG_CONFIG=/bin/false
make -j4 CC=$X-gcc LIBS="-L$P/lib -lnl-genl-3 -lnl-3 -lm" wpa_supplicant wpa_cli
$X-strip -o /out/wpa_supplicant wpa_supplicant; $X-strip -o /out/wpa_cli wpa_cli; ls -la /out
