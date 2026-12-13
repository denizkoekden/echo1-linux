// SPDX-License-Identifier: GPL-2.0-only
/*
 * codec an|mic|dac|laut|still|zustand|aus|pins: Audio-Codecs des Echo 1 fuer den DSP einrichten (Registerfolge wie Amazons Kernel 2.6.37,
 * prepare-Funktionen aus der Disassembly abgelesen). ADC A liefert BCLK/WCLK fuer McBSP1 (16 kHz, 8 Slots),
 * der DAC BCLK/WCLK fuer McBSP2 (48 kHz). Nach an/dac bleibt der DAC stumm, erst laut schaltet ihn nach
 * einer Pruefung auf. Der Verstaerker (gpio_129) wird hier nicht angefasst.
 * Assisted-by: Claude:claude-opus-5-5
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

struct wr { uint8_t page, reg, val; };
struct dwr { uint8_t dev, page, reg, val; };

/* DAC3203: Entzerrung und DRC-Koeffizienten */
static const struct wr dac_tab[] = {
	{44,12,0x00}, {44,13,0x80}, {44,14,0x52}, {44,16,0x00}, {44,17,0x80}, {44,18,0x52},
	{44,20,0x00}, {44,21,0x80}, {44,22,0x52}, {44,24,0x74}, {44,25,0x2e}, {44,26,0x2a},
	{44,28,0x95}, {44,29,0xa2}, {44,30,0x61}, {44,32,0x00}, {44,33,0x80}, {44,34,0x52},
	{44,36,0x00}, {44,37,0x80}, {44,38,0x52}, {44,40,0x00}, {44,41,0x80}, {44,42,0x52},
	{44,44,0x74}, {44,45,0x2e}, {44,46,0x2a}, {44,48,0x95}, {44,49,0xa2}, {44,50,0x61},
	{44,52,0x7f}, {44,53,0x55}, {44,54,0x18}, {44,56,0x80}, {44,57,0xaa}, {44,58,0xe8},
	{44,60,0x7f}, {44,61,0x55}, {44,62,0x18}, {44,64,0x7f}, {44,65,0x54}, {44,66,0xde},
	{44,68,0x81}, {44,69,0x55}, {44,70,0x5d}, {45,20,0x74}, {45,21,0xae}, {45,22,0x7c},
	{45,24,0x8b}, {45,25,0x51}, {45,26,0x84}, {45,28,0x74}, {45,29,0xae}, {45,30,0x7c},
	{45,32,0x74}, {45,33,0x2e}, {45,34,0x2a}, {45,36,0x95}, {45,37,0xa2}, {45,38,0x61},
	{45,40,0x74}, {45,41,0xae}, {45,42,0x7c}, {45,44,0x8b}, {45,45,0x51}, {45,46,0x84},
	{45,48,0x74}, {45,49,0xae}, {45,50,0x7c}, {45,52,0x74}, {45,53,0x2e}, {45,54,0x2a},
	{45,56,0x95}, {45,57,0xa2}, {45,58,0x61}, {45,60,0x7f}, {45,61,0x55}, {45,62,0x18},
	{45,64,0x80}, {45,65,0xaa}, {45,66,0xe8}, {45,68,0x7f}, {45,69,0x55}, {45,70,0x18},
	{45,72,0x7f}, {45,73,0x54}, {45,74,0xde}, {45,76,0x81}, {45,77,0x55}, {45,78,0x5d},
	{46,52,0x7f}, {46,53,0xff}, {46,54,0xff}, {46,55,0x00}, {46,56,0x00}, {46,57,0x00},
	{46,58,0x00}, {46,59,0x00}, {46,60,0x00}, {46,61,0x00}, {46,62,0x00}, {46,63,0x00},
	{46,64,0x7f}, {46,65,0xff}, {46,66,0xff}, {46,67,0x00}, {46,68,0x00}, {46,69,0x00},
	{46,70,0x00}, {46,71,0x00}, {46,72,0x00}, {46,73,0x00}, {46,74,0x00}, {46,75,0x00},
	{0,68,0x67}, {0,69,0x00}, {0,70,0xc6}
};
/* ADC3101: Filterkoeffizienten; Eintraege fuer dev 2 gelten auch fuer 3 und 4 */
static const struct dwr adc_tab[] = {
	{1,4,14,0x7f}, {1,4,15,0x22}, {1,4,16,0x80}, {1,4,17,0xde}, {1,4,18,0x7f}, {1,4,19,0x22},
	{1,4,20,0x7f}, {1,4,21,0x21}, {1,4,22,0x81}, {1,4,23,0xba}, {1,4,78,0x7f}, {1,4,79,0x22},
	{1,4,80,0x80}, {1,4,81,0xde}, {1,4,82,0x7f}, {1,4,83,0x22}, {1,4,84,0x7f}, {1,4,85,0x21},
	{1,4,86,0x81}, {1,4,87,0xba}, {2,4,14,0x7f}, {2,4,15,0x22}, {2,4,16,0x80}, {2,4,17,0xde},
	{2,4,18,0x7f}, {2,4,19,0x22}, {2,4,20,0x7f}, {2,4,21,0x21}, {2,4,22,0x81}, {2,4,23,0xba},
	{2,4,78,0x7f}, {2,4,79,0x22}, {2,4,80,0x80}, {2,4,81,0xde}, {2,4,82,0x7f}, {2,4,83,0x22},
	{2,4,84,0x7f}, {2,4,85,0x21}, {2,4,86,0x81}, {2,4,87,0xba}
};

static int memfd, bus_adc, bus_dac, fehler;

static volatile uint32_t *map(uint32_t pa)
{
	static uint32_t base[8]; static volatile uint8_t *va[8]; int i;

	for (i = 0; i < 8 && va[i]; i++)
		if (base[i] == (pa & ~0xfffu))
			return (volatile uint32_t *)(va[i] + (pa & 0xfff));
	base[i] = pa & ~0xfffu;
	va[i] = mmap(NULL, 0x1000, PROT_READ | PROT_WRITE, MAP_SHARED, memfd, base[i]);
	if (va[i] == MAP_FAILED) { perror("mmap"); exit(1); }
	return (volatile uint32_t *)(va[i] + (pa & 0xfff));
}
static void mux(uint32_t pa, uint16_t v) { *(volatile uint16_t *)((volatile uint8_t *)map(pa & ~3u) + (pa & 2)) = v; }

static int xfer(int fd, uint8_t addr, uint8_t *b, int n, uint8_t *in)
{
	struct i2c_msg m[2] = { { addr, 0, n, b }, { addr, I2C_M_RD, 1, in } };
	struct i2c_rdwr_ioctl_data d = { m, in ? 2 : 1 };

	if (ioctl(fd, I2C_RDWR, &d) >= 0)
		return 0;
	fprintf(stderr, "I2C %02x reg %02x: %s\n", addr, b[0], strerror(errno));
	fehler++;
	return -1;
}
/* dev 0 = DAC, 1..4 = ADC A..D */
static void w(int dev, int page, int reg, int val)
{
	static int cur[5] = { -1, -1, -1, -1, -1 };
	int fd = dev ? bus_adc : bus_dac; uint8_t a = dev ? 0x17 + dev : 0x18, b[2];

	if (cur[dev] != page) { b[0] = 0; b[1] = page; xfer(fd, a, b, 2, NULL); cur[dev] = page; }
	b[0] = reg; b[1] = val; xfer(fd, a, b, 2, NULL);
	if (!page && reg == 1) cur[dev] = -1;	/* Software-Reset */
}
static int r(int dev, int reg)	/* Seite 0 muss gewaehlt sein */
{
	int fd = dev ? bus_adc : bus_dac; uint8_t a = dev ? 0x17 + dev : 0x18, b = reg, v = 0;

	xfer(fd, a, &b, 1, &v);
	return v;
}
static void takt(void)
{
	*map(0x48306d70) |= 1 << 7;	/* PRM_CLKOUT_CTRL: sys_clkout1, 19,2 MHz */
	usleep(1000);
}
static void adc_reset(void)	/* gpio_85 */
{
	volatile uint32_t *oe = map(0x49052034), *clr = map(0x49052090), *set = map(0x49052094);

	*set = 1 << 21; *oe &= ~(1u << 21); usleep(300);
	*clr = 1 << 21; usleep(300);
	*set = 1 << 21; usleep(1000);
}
static void dac_res(int reset)	/* gpio_74, aktiv low; immer treiben, der Pin haengt sonst in der Luft */
{
	*map(reset ? 0x49052090 : 0x49052094) = 1 << 10;
	*map(0x49052034) &= ~(1u << 10);
}
static int lies(int page, int reg)
{
	w(0, page, 0, page);
	return r(0, reg);
}
/* Wie viele Register weichen von dem ab, was lautsprecher() schreibt? 0 = Chip ist seit unserem letzten Reset versorgt */
static int abweichung(int tabelle)	/* die Tabelle ist nur lesbar, solange der DAC aus ist */
{
	static const struct wr fest[] = { {0,27,77}, {0,13,0}, {0,14,128}, {0,52,20}, {0,60,2}, {0,67,23}, {0,82,17}, {0,6,5}, {1,1,8}, {1,10,51} };
	unsigned i; int n = 0;

	for (i = 0; i < sizeof(fest) / sizeof(*fest); i++) n += lies(fest[i].page, fest[i].reg) != fest[i].val;
	for (i = 0; tabelle && i < sizeof(dac_tab) / sizeof(*dac_tab); i++) n += lies(dac_tab[i].page, dac_tab[i].reg) != dac_tab[i].val;
	return n;
}
static void mikrofone(void)
{
	enum { P = 1, J = 5, D = 1200, AOSR = 128, NADC = 8, MADC = 6, BCLKN = 3 };
	static const uint8_t slot[] = { 0, 1, 33, 65, 97 };	/* Bitversatz: je ADC zwei 16-Bit-Slots */
	unsigned i; int d;

	for (d = 1; d < 5; d++) w(d, 0, 1, 1);
	usleep(20000);
	w(1, 0, 4, 3);				/* PLL aus MCLK */
	for (d = 2; d < 5; d++) w(d, 0, 4, 1);	/* Takt vom BCLK des ersten ADC */
	w(1, 0, 5, 0); w(1, 0, 18, 0); w(1, 0, 19, 0); w(1, 0, 30, 0);
	for (d = 2; d < 5; d++) {
		w(d, 0, 18, 0x81); w(d, 0, 19, 0x82); w(d, 0, 5, P << 4 | 1); w(d, 0, 20, AOSR);
	}
	w(1, 0, 20, AOSR);
	w(1, 0, 18, NADC); w(1, 0, 18, NADC | 0x80); w(1, 0, 18, NADC);
	w(1, 0, 19, MADC | 0x80); w(1, 0, 30, BCLKN | 0x80);
	w(1, 0, 6, J); w(1, 0, 7, D >> 8); w(1, 0, 8, D & 255); w(1, 0, 5, P << 4 | 0x81);
	w(1, 0, 27, 77); w(1, 0, 29, 14);	/* DSP-Modus, 16 Bit, BCLK/WCLK als Ausgang */
	for (d = 2; d < 5; d++) { w(d, 0, 27, 65); w(d, 0, 29, 14); }
	for (i = 0; i < sizeof(adc_tab) / sizeof(*adc_tab); i++)
		for (d = adc_tab[i].dev; d < 5; d++) {
			w(d, adc_tab[i].page, adc_tab[i].reg, adc_tab[i].val);
			if (adc_tab[i].dev != 2) break;
		}
	for (d = 1; d < 5; d++) w(d, 0, 53, 16);
	for (d = 1; d < 5; d++) w(d, 0, 61, 2);
	for (d = 1; d < 5; d++) {
		w(d, 0, 83, 0); w(d, 0, 84, 0);
		w(d, 1, 51, 80); w(d, 1, 52, 0xf3); w(d, 1, 55, 0xf3); w(d, 1, 59, 40); w(d, 1, 60, 40);
		w(d, 0, 81, 0xc2); w(d, 0, 82, 0);	/* ADC ein, Stummschaltung aus */
	}
	w(1, 0, 18, NADC | 0x80);
	usleep(100000);
	for (d = 1; d < 5; d++) w(d, 0, 38, 3);	/* Slotbetrieb */
	for (d = 1; d < 5; d++) w(d, 0, 28, slot[d]);
	for (d = 1; d < 5; d++) w(d, 0, 53, 18);	/* DOUT ein */
}
/* Ausgang auf 0 fahren, knallt am Ende: nur wenn ein Reset wirklich sein muss */
static void runter(void)
{
	w(0, 0, 64, 12);
	w(0, 1, 2, 9);
	if (r(0, 9) & 0x30) { usleep(1000000); w(0, 1, 9, 0); }
}
/* Erst die Ausgangsstufe, dann die Referenz: so folgt ihr der Ausgang langsam. Andersherum knallt es */
static void hoch(void)
{
	w(0, 1, 20, 0); w(0, 1, 123, 0); w(0, 1, 9, 48);
	w(0, 1, 2, 1); usleep(1500000);
}
/* Takte einstellen; die Teiler fuer DAC und ADC schaltet erst lautsprecher() ein */
static void dac_takte(void)
{
	enum { P = 1, J = 5, D = 1200, DOSR = 128, NDAC = 2, MDAC = 8, AOSR = 128, NADC = 2, MADC = 8, BCLKN = 4 };

	w(0, 0, 27, 77); w(0, 0, 29, 8); w(0, 0, 33, 0); w(0, 0, 4, 3); w(0, 0, 5, 0);
	w(0, 0, 11, 0); w(0, 0, 12, 0); w(0, 0, 18, 0); w(0, 0, 19, 0); w(0, 0, 30, 0);
	w(0, 0, 13, DOSR >> 8); w(0, 0, 14, DOSR & 255); w(0, 0, 20, AOSR);
	w(0, 0, 11, NDAC); w(0, 0, 12, MDAC | 0x80); w(0, 0, 18, NADC);
	w(0, 0, 11, NDAC | 0x80); w(0, 0, 18, NADC | 0x80); w(0, 0, 11, NDAC); w(0, 0, 18, NADC);
	w(0, 0, 12, MDAC | 0x80); w(0, 0, 19, MADC | 0x80); w(0, 0, 30, BCLKN | 0x80);
	w(0, 0, 6, J); w(0, 0, 7, D >> 8); w(0, 0, 8, D & 255); w(0, 0, 5, P << 4 | 0x81);
}
/* Der Filterspeicher ist nur lesbar, wenn der DAC wirklich aus ist. Das meldet er nur bei laufendem Analogteil */
static int dac_aus(void)
{
	int i;

	w(0, 0, 63, 0x14);
	for (i = 0; i < 50 && lies(0, 37) & 0x88; i++) usleep(10000);
	return i < 50;
}
/* Vor einem Neustart: nur den digitalen Teil aus. Ausgang und Referenz bleiben stehen, jede Aenderung daran knallt.
 * Danach fehlt dem DSP der Takt */
static void still(void)
{
	w(0, 0, 64, 12); usleep(50000);
	if (!(lies(1, 2) & 8)) dac_aus();
}
static void lautsprecher(void)
{
	unsigned i; int fest, tab = 0, warm;

	dac_res(0); usleep(1000);
	w(0, 0, 64, 12); w(0, 0, 63, 0x14);
	/* Stimmen die Festregister, hatte der Chip seit unserem letzten Start Strom. Dann kein Reset, der knallt */
	fest = abweichung(0); warm = !fest;
	if (warm) {
		int aus = lies(1, 2) & 8;

		if (!aus) dac_aus();
		dac_takte();
		if (aus) hoch();
		tab = dac_aus() ? abweichung(1) : -1;
		if (tab) { runter(); warm = 0; }
	}
	printf("DAC %s (registers %d, filters %d)\n", warm ? "kept" : "reset", fest, tab);
	if (!warm) {	/* nach dem Einschalten ist der Filterspeicher zufaellig: ohne Reset volles Rauschen */
		dac_res(1); usleep(1000); dac_res(0); usleep(10000);
		w(0, 0, 1, 1); usleep(20000);
		w(0, 0, 64, 12);
		dac_takte();
		w(0, 0, 53, 16); w(0, 0, 60, 2); w(0, 1, 1, 8); w(0, 1, 2, 9); usleep(10000);	/* Analogteil noch aus */
		w(0, 0, 48, 65); w(0, 0, 52, 20); w(0, 0, 56, 0); w(0, 0, 67, 23); w(0, 0, 82, 17);
		for (i = 0; i < sizeof(dac_tab) / sizeof(*dac_tab); i++)
			w(0, dac_tab[i].page, dac_tab[i].reg, dac_tab[i].val);
		w(0, 1, 10, 51);
		if ((tab = abweichung(1))) { fprintf(stderr, "DAC: %d Register falsch, Ausgang bleibt aus\n", tab); fehler++; return; }
		w(0, 1, 12, 8); w(0, 1, 13, 8); w(0, 1, 16, 0); w(0, 1, 17, 0);
		hoch();
	}
	w(0, 0, 65, 0x81); w(0, 0, 66, 0x81);
	w(0, 1, 51, 104);
	w(0, 0, 18, 2 | 0x80); w(0, 0, 11, 2 | 0x80); w(0, 0, 63, 213); usleep(100000);
	w(0, 0, 28, 1); w(0, 0, 53, 18);	/* bleibt stumm bei -63,5 dB, siehe laut() */
}
/* In 2-dB-Schritten auf die Lautstaerke, die Amazons Dienst schon eingestellt hat; stumm bleiben, wenn der Chip nicht stimmt oder die Filter uebersteuern */
static int laut(void)
{
	int i = abweichung(0), v, ziel = (int8_t)lies(0, 65);

	if (i || (lies(0, 37) & 0x88) != 0x88 || lies(0, 63) != 213) {
		fprintf(stderr, "DAC nicht bereit: %d Abweichungen, 37=%02x 63=%02x\n", i, lies(0, 37), lies(0, 63));
		w(0, 0, 64, 12);
		return 1;
	}
	lies(0, 42); usleep(300000);	/* Ueberlaufmerker loeschen */
	if (ziel > 0) ziel = 0;
	for (v = ziel < -127 ? ziel : -127; ; v = v + 4 < ziel ? v + 4 : ziel) {
		if ((i = lies(0, 42)) & 0xc0) {
			w(0, 0, 64, 12);
			fprintf(stderr, "DAC uebersteuert bei %d/2 dB (42=%02x), bleibt stumm\n", v, i);
			return 1;
		}
		w(0, 0, 65, v & 255); w(0, 0, 66, v & 255); w(0, 0, 64, 0);
		if (v >= ziel) break;
		usleep(20000);
	}
	usleep(200000);
	if ((i = lies(0, 42)) & 0xc0) { w(0, 0, 64, 12); fprintf(stderr, "DAC uebersteuert (42=%02x), bleibt stumm\n", i); return 1; }
	return 0;
}
/* Registerauszug des DAC, aendert nur die Seitenwahl */
static void zustand(void)
{
	static const int seiten[] = { 0, 1, 44, 45, 46, 47, 48, 49, 50, 51, 52 };
	unsigned s; int i;

	printf("Pad gpio_74 %08x, OE %08x, OUT %08x, sys_clkout1 %08x, CLKOUT_CTRL %08x\n", *map(0x480020e4), *map(0x49052034),
	       *map(0x4905203c), *map(0x48002a18), *map(0x48306d70));
	for (s = 0; s < sizeof(seiten) / sizeof(*seiten); s++)
		for (i = 0; i < 128; i++) {
			if (i % 32 == 0) printf("S%02d:%02x ", seiten[s], i);
			printf("%02x%s", lies(seiten[s], i), i % 32 == 31 ? "\n" : "");
		}
	printf("%d Abweichungen\n", abweichung(1));
	lies(0, 0);
}
/* Flanken an den McBSP-Pins zaehlen; Pins dafuer kurz auf GPIO (Modus 4), nur bei ausgeschaltetem DSP sinnvoll */
static void pins(void)
{
	static const struct { const char *n; uint32_t mux; int gpio; } p[] = {
		{ "McBSP1 CLKR", 0x4800218c, 156 }, { "McBSP1 FSR", 0x4800218e, 157 }, { "McBSP1 DR", 0x48002192, 159 },
		{ "McBSP1 CLKS", 0x48002194, 160 }, { "McBSP1 FSX", 0x48002196, 161 }, { "McBSP1 CLKX", 0x48002198, 162 },
		{ "McBSP2 FSX", 0x4800213c, 116 }, { "McBSP2 CLKX", 0x4800213e, 117 },
	};
	static const uint32_t bank[] = { 0x48310000, 0x49050000, 0x49052000, 0x49054000, 0x49056000, 0x49058000 };
	unsigned i, n;

	for (i = 0; i < sizeof(p) / sizeof(*p); i++) {
		uint32_t b = bank[p[i].gpio / 32], m = 1u << (p[i].gpio % 32), v, alt = 2, fl = 0, hoch = 0;
		uint16_t sich = *map(p[i].mux & ~3u) >> (p[i].mux & 2 ? 16 : 0);

		*map(b + 0x34) |= m;			/* Eingang */
		mux(p[i].mux, 0x0104);
		for (n = 0; n < 400000; n++) {
			v = !!(*map(b + 0x38) & m);
			if (alt != 2 && v != alt) fl++;
			hoch += v; alt = v;
		}
		mux(p[i].mux, sich);
		printf("%-12s gpio_%d mux %04x: %u Flanken, %u %% high\n", p[i].n, p[i].gpio, sich, fl, hoch / (n / 100));
	}
}

int main(int c, char **v)
{
	const char *was = c > 1 ? v[1] : "an";

	memfd = open("/dev/mem", O_RDWR | O_SYNC);
	bus_adc = open("/dev/i2c-1", O_RDWR); bus_dac = open("/dev/i2c-2", O_RDWR);
	if (memfd < 0 || bus_adc < 0 || bus_dac < 0) { perror("open"); return 1; }
	if (!strcmp(was, "pins")) { pins(); return 0; }
	if (!strcmp(was, "aus")) {
		for (int d = 0; d < 5; d++) w(d, 0, 1, 1);
		*map(0x48306d70) &= ~(1u << 7);
		return !!fehler;
	}
	if (!strcmp(was, "still")) { still(); return !!fehler; }
	if (!strcmp(was, "zustand")) { zustand(); return !!fehler; }
	if (!strcmp(was, "laut")) return laut() || fehler;
	takt();
	if (strcmp(was, "dac")) { adc_reset(); mikrofone(); }
	if (strcmp(was, "mic")) lautsprecher();
	for (int d = 0; d < 5; d++) w(d, 0, 28, d ? (int[]){ 0, 1, 33, 65, 97 }[d] : 1);	/* alle auf Seite 0 */
	printf("ADC A Status 36=%02x 94=%02x, DAC 37=%02x 38=%02x, I2C-Fehler %d\n", r(1, 36), r(1, 94), r(0, 37), r(0, 38), fehler);
	return !!fehler;
}
