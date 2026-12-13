// SPDX-License-Identifier: GPL-2.0-only
/* Minimaler kexec-Lader fuer ARM: kx <zImage> <dtb> [initrd.cpio]; das DTB nennt die initrd fest bei IADDR */
#include <fcntl.h>
#include <linux/kexec.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#define ZADDR 0x82000000UL
#define DADDR 0x88000000UL
#define IADDR 0x86000000UL
#define ISIZE 0x01000000UL
#define PAGE(x) (((x) + 4095UL) & ~4095UL)

static void *slurp(const char *p, size_t *n)
{
	struct stat st;
	size_t got = 0;
	ssize_t r;
	char *b;
	int fd = open(p, O_RDONLY);

	if (fd < 0 || fstat(fd, &st) || !(b = calloc(1, PAGE(st.st_size)))) {
		perror(p);
		exit(1);
	}
	while ((r = read(fd, b + got, st.st_size - got)) > 0)
		got += r;
	close(fd);
	*n = got;
	return b;
}

int main(int c, char **v)
{
	struct kexec_segment s[3];
	size_t z, d, i = 0;
	unsigned char *zi, *dt;
	void *ird;

	if (c != 3 && c != 4) {
		fprintf(stderr, "kx <zImage> <dtb> [initrd]\n");
		return 1;
	}
	zi = slurp(v[1], &z);
	dt = slurp(v[2], &d);
	if (z < 64 || *(unsigned *)(zi + 0x24) != 0x016f2818 || d < 8 || *(unsigned *)dt != 0xedfe0dd0) {
		fprintf(stderr, "kein zImage oder DTB\n");
		return 1;
	}
	s[0] = (struct kexec_segment){ zi, z, (void *)ZADDR, PAGE(z) };
	s[1] = (struct kexec_segment){ dt, d, (void *)DADDR, PAGE(d) };
	if (c == 4) {
		ird = slurp(v[3], &i);
		if (i > ISIZE) {
			fprintf(stderr, "initrd zu gross\n");
			return 1;
		}
		s[2] = (struct kexec_segment){ ird, i, (void *)IADDR, ISIZE };
	}
	if (syscall(SYS_kexec_load, ZADDR, (unsigned long)(c - 1), s, KEXEC_ARCH_ARM)) {
		perror("kexec_load");
		return 1;
	}
	printf("geladen, starte\n");
	fflush(stdout);
	sync();
	sleep(1);
	syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2, LINUX_REBOOT_CMD_KEXEC, 0);
	perror("reboot");
	return 1;
}
