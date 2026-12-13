// SPDX-License-Identifier: GPL-2.0-only
// cmemtest: prueft cmemk mit TIs Benutzerbibliothek; Gegenprobe ueber /dev/mem (ungecacht)
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include <cmem.h>
#define OK(n, c) printf("%s %s\n", (c) ? "ok    " : "FEHLER", n)
#define W (83000 / 4)
int main(void)
{
	CMEM_AllocParams p = { CMEM_HEAP, CMEM_CACHED, 4096 }, q = { CMEM_HEAP, CMEM_NONCACHED, 4096 };
	unsigned long base; size_t size; int i, bad;
	OK("init", CMEM_init() == 0);
	OK("version", (CMEM_getVersion() >> 16) == 0x300);
	OK("getBlock", !CMEM_getBlock(&base, &size)); printf("       Block %#lx+%#zx\n", base, size);
	unsigned *a = CMEM_alloc2(0, W * 4, &p), *b = CMEM_alloc2(0, 9612, &q), *big;
	OK("alloc", a && b);
	unsigned long pa = CMEM_getPhys(a), pb = CMEM_getPhys(b);
	printf("       phys %#lx %#lx, Mitte %#lx\n", pa, pb, CMEM_getPhys(a + 5000));
	OK("getPhys", pa >= base && pb > pa && CMEM_getPhys(a + 5000) == pa + 20000);
	volatile unsigned *m = mmap(0, 0x200000, 3, MAP_SHARED, open("/dev/mem", O_RDWR | O_SYNC), base);
	volatile unsigned *ma = m + (pa - base) / 4, *mb = m + (pb - base) / 4;
	for (i = 0; i < W; i++) ma[i] = 0x11111111;
	CMEM_cacheInv(a, W * 4);
	for (i = bad = 0; i < W; i++) bad += a[i] != 0x11111111;
	OK("RAM -> CPU nach Inv", !bad);
	for (i = 0; i < W; i++) a[i] = i ^ 0xa5a50000;
	for (i = bad = 0; i < W; i++) bad += ma[i] != (i ^ 0xa5a50000);
	printf("       vor Wb noch %d alte Worte im RAM (Cache wirkt)\n", bad);
	OK("cacheWb", !CMEM_cacheWb(a, W * 4));
	for (i = bad = 0; i < W; i++) bad += ma[i] != (i ^ 0xa5a50000);
	OK("CPU -> RAM nach Wb", !bad);
	for (i = 0; i < W; i++) ma[i] = ~i;
	CMEM_cacheInv(a, W * 4);
	for (i = bad = 0; i < W; i++) bad += a[i] != ~i;
	OK("RAM -> CPU nach 2. Inv", !bad);
	b[0] = 0x12345678; OK("ungecacht sofort sichtbar", mb[0] == 0x12345678);
	OK("zu gross abgelehnt", !CMEM_alloc2(0, 0x200000, &p));
	OK("free", !CMEM_free(a, &p) && !CMEM_free(b, &q));
	big = CMEM_alloc2(0, 0x200000, &q); OK("alles frei", big && !CMEM_free(big, &q));
	CMEM_alloc2(0, 4096, &p);	/* absichtlich offen: release() muss aufraeumen */
	return 0;
}
