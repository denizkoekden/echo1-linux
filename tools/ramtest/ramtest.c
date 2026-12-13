// SPDX-License-Identifier: GPL-2.0-only
// ramtest <sek> <runden> <MB> [emr2]: Muster in RAM legen, schlafen, gekippte Bits mit physischer Adresse melden.
// Vergleicht auch den Kernel-Code ab 0x80100000 mit zwei Kopien und repariert ihn. emr2 (hex) setzt vorher SDRC_EMR2_0.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define TEXT 0x80100000u
#define TLEN 0x900000u
typedef volatile uint32_t v32;

static uint32_t phys(void *p)
{
	uint64_t e = 0;
	int fd = open("/proc/self/pagemap", O_RDONLY);
	pread(fd, &e, 8, (uintptr_t)p / 4096 * 8);
	close(fd);
	return (uint32_t)((e & ((1ull << 55) - 1)) << 12) | ((uintptr_t)p & 4095);
}

int main(int c, char **a)
{
	int sec = atoi(a[1]), rounds = atoi(a[2]);
	size_t n = (size_t)atoi(a[3]) << 18;
	int fd = open("/dev/mem", O_RDWR);
	int fs = open("/dev/mem", O_RDWR | O_SYNC);
	v32 *sdrc = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fs, 0x6d000000);
	v32 *text = mmap(0, TLEN, PROT_READ | PROT_WRITE, MAP_SHARED, fd, TEXT);
	uint32_t *b = mmap(0, n * 4, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_POPULATE, -1, 0);
	uint32_t *s1 = malloc(TLEN), *s2 = malloc(TLEN);

	if (sdrc == MAP_FAILED || text == MAP_FAILED || b == MAP_FAILED || !s1 || !s2 || mlockall(MCL_CURRENT))
		return perror("ramtest"), 1;
	memcpy(s1, (void *)text, TLEN);
	memcpy(s2, s1, TLEN);
	printf("EMR2 %08x POWER %08x\n", sdrc[0x8c / 4], sdrc[0x70 / 4]);
	if (c > 4) {
		sdrc[0x8c / 4] = strtoul(a[4], 0, 16);
		usleep(1000);
		printf("EMR2 neu %08x\n", sdrc[0x8c / 4]);
	}
	for (int r = 1; r <= rounds; r++) {
		unsigned up = 0, dn = 0, k = 0, bank[4] = {0}, bit[32] = {0};
		// jede zweite Seite 0 bzw. F, Runde wechselt ab
		for (size_t i = 0; i < n; i++)
			b[i] = ((i >> 10) + r) & 1 ? ~0u : 0;
		fflush(stdout);
		sleep(sec);
		for (size_t i = 0; i < n; i++) {
			uint32_t w = ((i >> 10) + r) & 1 ? ~0u : 0, d = b[i] ^ w;
			if (!d)
				continue;
			uint32_t p = phys(&b[i]);
			if (w) dn++; else up++;
			bank[p >> 26 & 3]++;
			for (int j = 0; j < 32; j++)
				bit[j] += d >> j & 1;
			if (k++ < 12)
				printf("  %08x: %08x statt %08x\n", p, b[i], w);
		}
		printf("Runde %d: 0->1 %u, 1->0 %u Worte, je 64 MB %u/%u/%u/%u, Bits", r, up, dn, bank[0], bank[1], bank[2], bank[3]);
		for (int j = 0; j < 32; j++)
			if (bit[j])
				printf(" %d:%u", j, bit[j]);
		puts("");
		k = 0;
		for (size_t i = 0; i < TLEN / 4; i++)
			if (text[i] != s1[i] && s1[i] == s2[i]) {
				if (k++ < 12)
					printf("  Kernel %08zx: %08x statt %08x\n", TEXT + i * 4, text[i], s1[i]);
				text[i] = s1[i];
			}
		printf("  Kernel-Code: %u Worte gekippt (repariert)\n", k);
	}
	puts("RAMTEST-ENDE");
}
