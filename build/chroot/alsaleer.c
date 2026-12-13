// SPDX-License-Identifier: MIT
/*
 * alsaleer.so: Platzhalter fuer libasound, per LD_PRELOAD unter audioproxyd.
 * Der Dienst oeffnet die PCMs nur, den Ton macht der DSP. Regler landen im Protokoll und in /tmp/alsaleer.ctl,
 * Regler 1 (DAC-Lautstaerke, 0 bis 175 wie in Amazons Treiber, 0,5 dB je Stufe, 127 = 0 dB) geht direkt in den DAC3203 (i2c-2, 0x18).
 * Assisted-by: Claude:claude-opus-5-5
 */
typedef __SIZE_TYPE__ size_t;
void *memset(void *, int, size_t);
char *strncpy(char *, const char *, size_t);
#define PUB __attribute__((visibility("default")))
extern int dprintf(int, const char *, ...);
extern int open(const char *, int, ...);
extern int close(int);
extern int ioctl(int, unsigned long, ...);
extern long write(int, const void *, size_t);

struct id { unsigned int iface, numid; char name[64]; };
struct val { struct id id; long v[8]; };
static int pcm[2], ctl;

static void dac(long l, long r)
{
	unsigned char b[3][2] = { { 0, 0 }, { 0x41, 0 }, { 0x42, 0 } };	/* Seite 0, links, rechts */
	int i, ok = 1, f = open("/dev/i2c-2", 2);

	l = l < 0 ? 0 : l > 175 ? 175 : l;	/* bis +24 dB, dahinter begrenzt der DRC des DAC */
	r = r < 0 ? 0 : r > 175 ? 175 : r;
	b[1][1] = l - 127;
	b[2][1] = r - 127;
	if (f < 0 || ioctl(f, 0x0706, 0x18) < 0)	/* I2C_SLAVE_FORCE */
		ok = 0;
	for (i = 0; ok && i < 3; i++)
		ok = write(f, b[i], 2) == 2;
	if (f >= 0)
		close(f);
	dprintf(2, "DAC %02x %02x %s\n", b[1][1], b[2][1], ok ? "ok" : "FEHLER");
}

static void note(const struct val *v)
{
	int f = open("/tmp/alsaleer.ctl", 02001 | 0100, 0644);	/* O_WRONLY|O_APPEND|O_CREAT */

	dprintf(2, "regler '%s' #%u = %ld %ld\n", v->id.name, v->id.numid, v->v[0], v->v[1]);
	if (f >= 0) {
		dprintf(f, "%u|%s|%ld|%ld\n", v->id.numid, v->id.name, v->v[0], v->v[1]);
		close(f);
	}
	if (v->id.numid == 1)
		dac(v->v[0], v->v[1]);
}

PUB int snd_pcm_open(void **h, const char *n, int s, int m)
{ dprintf(2, "pcm_open %s richtung %d\n", n, s); *h = &pcm[s & 1]; return 0; }
PUB int snd_pcm_close(void *h) { return 0; }
PUB int snd_pcm_drop(void *h) { return 0; }
PUB int snd_pcm_prepare(void *h) { dprintf(2, "pcm_prepare %d\n", h == &pcm[1]); return 0; }
PUB int snd_pcm_resume(void *h) { return 0; }
PUB int snd_pcm_get_params(void *h, unsigned long *b, unsigned long *p) { *b = 4096; *p = 1024; return 0; }
PUB size_t snd_pcm_hw_params_sizeof(void) { return 64; }
PUB int snd_pcm_hw_params(void *h, void *p) { return 0; }
PUB int snd_pcm_hw_params_any(void *h, void *p) { return 0; }
PUB int snd_pcm_hw_params_set_access(void *h, void *p, int v) { return 0; }
PUB int snd_pcm_hw_params_set_format(void *h, void *p, int v) { return 0; }
PUB int snd_pcm_hw_params_set_channels(void *h, void *p, unsigned int v) { dprintf(2, "pcm kanaele %u\n", v); return 0; }
PUB int snd_pcm_hw_params_set_rate_near(void *h, void *p, unsigned int *v, int *d) { dprintf(2, "pcm rate %u\n", *v); return 0; }
PUB const char *snd_strerror(int e) { return "alsaleer"; }

PUB int snd_ctl_open(void **h, const char *n, int m) { *h = &ctl; return 0; }
PUB int snd_ctl_close(void *h) { return 0; }
PUB size_t snd_ctl_elem_id_sizeof(void) { return sizeof(struct id); }
PUB size_t snd_ctl_elem_info_sizeof(void) { return sizeof(struct id); }
PUB size_t snd_ctl_elem_value_sizeof(void) { return sizeof(struct val); }
PUB void snd_ctl_elem_id_clear(struct id *i) { memset(i, 0, sizeof(*i)); }
PUB void snd_ctl_elem_id_set_interface(struct id *i, int v) { i->iface = v; }
PUB void snd_ctl_elem_id_set_numid(struct id *i, unsigned int v) { i->numid = v; }
PUB void snd_ctl_elem_id_set_name(struct id *i, const char *n) { strncpy(i->name, n, sizeof(i->name) - 1); }
PUB void snd_ctl_elem_info_set_id(struct id *o, const struct id *i) { *o = *i; }
PUB void snd_ctl_elem_info_get_id(const struct id *o, struct id *i) { *i = *o; }
PUB int snd_ctl_elem_info(void *h, struct id *o) { return 0; }
PUB void snd_ctl_elem_value_set_id(struct val *v, const struct id *i) { v->id = *i; }
PUB void snd_ctl_elem_value_set_integer(struct val *v, unsigned int n, long x) { if (n < 8) v->v[n] = x; }
PUB void snd_ctl_elem_value_set_enumerated(struct val *v, unsigned int n, unsigned int x) { if (n < 8) v->v[n] = x; }
PUB int snd_ctl_elem_write(void *h, struct val *v) { note(v); return 0; }
