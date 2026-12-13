// SPDX-License-Identifier: GPL-2.0-only
// wlscan <dev>: WLAN-Scan über Wireless Extensions, zeigt nur Kanal/Frequenz und Pegel (keine SSIDs)
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <linux/types.h>
#include <linux/if.h>
#include <linux/wireless.h>
#include <unistd.h>

int main(int c, char **v)
{
	static char buf[65535];
	struct iwreq r;
	int s = socket(AF_INET, SOCK_DGRAM, 0), n = 0, i;

	memset(&r, 0, sizeof r);
	strncpy(r.ifr_name, v[1], IFNAMSIZ - 1);
	if (ioctl(s, SIOCSIWSCAN, &r))
		return perror("SIWSCAN"), 1;
	for (i = 0; i < 40; i++) {
		usleep(500000);
		r.u.data.pointer = buf;
		r.u.data.length = sizeof buf;
		r.u.data.flags = 0;
		if (!ioctl(s, SIOCGIWSCAN, &r))
			break;
		if (errno != EAGAIN)
			return perror("GIWSCAN"), 1;
	}
	for (char *p = buf; p + IW_EV_LCP_LEN <= buf + r.u.data.length;) {
		struct iw_event e;
		memcpy(&e, p, sizeof e);
		if (e.len < IW_EV_LCP_LEN)
			break;
		if (e.cmd == SIOCGIWAP)
			printf("\n%2d:", ++n);
		else if (e.cmd == SIOCGIWFREQ && e.u.freq.m > 1000)
			printf(" %d MHz", e.u.freq.e >= 6 ? e.u.freq.m : (int)(e.u.freq.m / (e.u.freq.e == 1 ? 100000 : 1)));
		else if (e.cmd == IWEVQUAL)
			printf(" %d dBm", (signed char)e.u.qual.level);
		p += e.len;
	}
	printf("\nSCAN-ENDE %d Netze\n", n);
}
