// SPDX-License-Identifier: GPL-2.0-only
/* fwstart.c: Amazons DSP-Firmware ueber DSPLink laden, starten, kurz beobachten, aufraeumen. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <dsplink.h>
#include <errbase.h>
#include <proc.h>
#include <pool.h>
#include <msgq.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/sem.h>

extern LINKCFG_Gpp LINKCFG_gppObject;
extern LINKCFG_DspConfig OMAP3530_SHMEM_Config;
LINKCFG_Object LINKCFG_config = { &LINKCFG_gppObject, { &OMAP3530_SHMEM_Config } };

static int st(const char *was, DSP_STATUS s)
{
	printf("%-7s%s: 0x%lx\n", DSP_SUCCEEDED(s) ? "ok" : "FEHLER", was, (unsigned long)s);
	fflush(stdout);
	return DSP_FAILED(s);
}

static void probe(void)
{
	uint32_t a[6] = { 0 };
	int h = open("/dev/dsplink", O_SYNC | O_RDWR), r, s;
	void *p;

	r = ioctl(h, 0xC018E02F, a);
	printf("open %d ioctl %d phys 0x%x\n", h, r, a[1]);
	p = mmap(NULL, 64, PROT_READ | PROT_WRITE, MAP_SHARED, h, (off_t)a[1]);
	printf("mmap %p errno %d\n", p, errno); errno = 0;
	s = semget(ftok("/dev/dsplink", 1), 1, 0666 | IPC_CREAT);
	printf("semget %d errno %d\n", s, errno); errno = 0;
	r = semctl(s, 0, SETVAL, 1); printf("semctl %d errno %d\n", r, errno); errno = 0;
	struct sembuf sb = { 0, -1, 0 };
	r = semop(s, &sb, 1); printf("semop %d errno %d\n", r, errno); errno = 0;
	printf("val %d\n", semctl(s, 0, GETVAL));
	semctl(s, 0, IPC_RMID, 0);
	close(h);
}

int main(int c, char **v)
{
	const char *fw = c > 1 ? v[1] : "/kit/devnodeServer.x64P";
	int bis = c > 2 ? atoi(v[2]) : 9, warte = c > 3 ? atoi(v[3]) : 5, f = 1;
	Uint32 groesse[] = { 128, 4096 }, anzahl[] = { 32, 64 }, sym = 0;
	SMAPOOL_Attrs pa = { 2, groesse, anzahl, FALSE };
	ZCPYMQT_Attrs ma = { POOL_makePoolId(0, 0) };
	PROC_State ps;

	if (bis < 0) { probe(); return 0; }

	if (st("PROC_setup", PROC_setup(&LINKCFG_config))) return 1;
	if (bis < 1) goto weg;
	if (st("PROC_attach", PROC_attach(0, NULL))) goto weg;
	if (bis < 2) goto ab;
	if (st("POOL_open", POOL_open(POOL_makePoolId(0, 0), &pa))) goto ab;
	if (bis < 3) goto pool;
	if (st("PROC_load", PROC_load(0, (Char8 *)fw, 0, NULL))) goto pool;
	st("PROC_getSymbolAddress", PROC_GetSymbolAddress(0, (Char8 *)"DSPLINK_shmBaseAddress", &sym));
	printf("       DSPLINK_shmBaseAddress = 0x%lx\n", (unsigned long)sym);
	if (bis < 4) goto pool;
	if (st("PROC_start", PROC_start(0))) goto halt;
	f = 0;
	if (bis >= 5) f |= st("MSGQ_transportOpen", MSGQ_transportOpen(0, &ma));
	st("PROC_getState", PROC_getState(0, &ps));
	printf("       Zustand %d\n", (int)ps);
	sleep(warte);
	if (bis >= 5) st("MSGQ_transportClose", MSGQ_transportClose(0));
halt:
	st("PROC_stop", PROC_stop(0));
pool:
	st("POOL_close", POOL_close(POOL_makePoolId(0, 0)));
ab:
	st("PROC_detach", PROC_detach(0));
weg:
	st("PROC_destroy", PROC_destroy());
	printf("FERTIG %d\n", f);
	return f;
}
