# Echo 1st gen (2014, `doppler`) on mainline Linux: the sources

What the TECHO5 image for my Echo 1st gen needs besides TECHO5 itself: the U-Boot patch, the kernel configuration and patches,
the DSP modules for Linux 7.4, the small programs around Amazon's audio service, and the scripts I worked with. It runs on one
unit, a SK705DI.

The daemon and the root filesystem are in my forks, each on the `doppler` branch:

- [denizkoekden/techo5-t560](https://github.com/denizkoekden/techo5-t560/tree/doppler), the daemon
- [denizkoekden/techo5-dot](https://github.com/denizkoekden/techo5-dot/tree/doppler), the image and the [hardware page](https://github.com/denizkoekden/techo5-dot/blob/doppler/docs/hardware-doppler.md)

Nothing of Amazon's is in here. The image reads the DSP firmware, the audio service and the Wi-Fi calibration from the unit's own
eMMC at each boot.

The eMMC stays read-only, except when TECHO5 is installed on it: `tools/intern.sh` then writes to `main-A`, the system partition
that was empty on my unit, and the installed system keeps its data there. Yours may run Fire OS from that one. Check that and back
up the whole eMMC first. There is no installer that does this for you.

## What is where

| Path | What it is | License |
|---|---|---|
| `build/in/` | patch for [u-boot-echo](https://gitlab.com/AndreRH/u-boot-echo) at `e1ab9145`: SD card at 1 bit (from [echoroot2026](https://github.com/pzbitskiy/echoroot2026/tree/master/mmc)), no eMMC writes, RAM setup, watchdog handover, start of TECHO5 from the card or the eMMC | GPL-2.0+ (U-Boot) |
| `build/linux74/` | Linux 7.4-rc6: configuration, device tree, three `ath6kl` patches | GPL-2.0 |
| `build/dspmod/cmem`, `lpm_omap3530`, `stockabi` | new modules with the interfaces Amazon's service expects | GPL-2.0 |
| `build/dspmod/port74.py`, `mkkbuild.py` | change TI's DSPLink 1.65.01.06 (its kernel part is GPL-2.0) to build on 7.4 | see TI's files |
| `build/dsptest/` | `codec` sets up the converters, with the register values and filter coefficients of Amazon's GPL-2.0 kernel driver, `fwstart` loads the DSP, `CFG_ECHO.c` is TI's configuration with this board's values | `codec` GPL-2.0, `CFG_ECHO.c` BSD (TI) |
| `build/chroot/alsaleer.c` | stand-in for `libasound` under Amazon's service | MIT |
| `tools/` | serial console, kexec loader, image and card scripts, sound and microphone measurements | where a file names one |

[COPYING](COPYING) is the text of the GPL, version 2.

The comments and the messages of the scripts are in German.

## Building

The paths are those of my working folder: the scripts expect the clones of `techo5` and `techo5-dot` in `techo5/`, and the
downloads unpacked in the Docker volume `echo1-src` (Linux 7.4-rc6, BusyBox 1.37.0) and in `build/dspmod/dsplink` (TI's DSPLink).
These aren't in here:

1. Containers: `docker build -t echo1-uboot build/docker-uboot` and `docker build -t echo1-linux build/docker-linux`
2. U-Boot: `build/in/build.sh` in `echo1-uboot`, with the U-Boot tree as `build/in/src.tar`
3. Kernel: `build/linux74/build.sh` in `echo1-linux`
4. DSPLink: `port74.py`, then `build/dspmod/bau.sh dl.sh`. `mkkbuild.py` takes its file list from the module in the unit's own Fire OS
5. The rest: `build/dspmod/bau.sh` with `cm.sh`, `lpm.sh`, `codec.sh` and `alsaleer.sh`
6. Image: `tools/doppler-image.sh`, card: `tools/doppler-karte.sh`

I haven't built all of it from a fresh clone of this repository yet.

## Thanks

To André Hentschel for [echoroot](https://gitlab.com/AndreRH/echoroot), the U-Boot tree and the mainline device tree, and to the
author of [echoroot2026](https://github.com/pzbitskiy/echoroot2026) for the wiring notes and the 1-bit SD patch.

I wrote this with an AI assistant (Claude Code) and ran it on my own unit.
