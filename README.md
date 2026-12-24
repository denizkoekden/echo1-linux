# Echo 1st gen (2014, `doppler`) on mainline Linux: the sources

What the TECHO5 image for my Echo 1st gen needs besides TECHO5 itself: the U-Boot patch, the kernel configuration and patches,
the DSP modules for Linux 7.4, the small programs around Amazon's audio service, and the scripts I worked with. It runs on one
unit, a SK705DI.

The daemon and the root filesystem are in my forks, each on the `doppler` branch:

- [denizkoekden/techo5-t560](https://github.com/denizkoekden/techo5-t560/tree/doppler), the daemon
- [denizkoekden/techo5-dot](https://github.com/denizkoekden/techo5-dot/tree/doppler), the image and the [hardware page](https://github.com/denizkoekden/techo5-dot/blob/doppler/docs/hardware-doppler.md)

Nothing of Amazon's is in here. The image reads the DSP firmware, the audio service and the Wi-Fi calibration from the unit's own
eMMC at each boot.

The eMMC stays read-only, except when TECHO5 is installed on it. The installer, `techo5-install`, and the
[instructions](https://github.com/denizkoekden/techo5-dot/blob/doppler/docs/install-doppler.md) are in the techo5-dot fork. It
makes a backup first, writes to the system partition Amazon's system isn't using and moves the start marker, and stops where a unit
doesn't look like mine. I tested it in QEMU with a copy of my unit's eMMC, not on a second Echo.

## What is where

| Path | What it is | License |
|---|---|---|
| `build/in/` | patch for [u-boot-echo](https://gitlab.com/AndreRH/u-boot-echo) at `e1ab9145`: SD card at 1 bit (from [echoroot2026](https://github.com/pzbitskiy/echoroot2026/tree/master/mmc)), no eMMC writes, RAM setup, watchdog handover, start of TECHO5 from the card or the eMMC | GPL-2.0+ (U-Boot) |
| `build/linux74/` | Linux 7.4-rc6: configuration, device tree, three `ath6kl` patches | GPL-2.0 |
| `build/dspmod/cmem`, `lpm_omap3530`, `stockabi` | new modules with the interfaces Amazon's service expects | GPL-2.0 |
| `build/dspmod/port74.py`, `mkkbuild.py` | change TI's DSPLink 1.65.01.06 (its kernel part is GPL-2.0) to build on 7.4 | see TI's files |
| `build/dsptest/` | `codec` sets up the converters, with the register values and filter coefficients of Amazon's GPL-2.0 kernel driver, `fwstart` loads the DSP, `CFG_ECHO.c` is TI's configuration with this board's values | `codec` GPL-2.0, `CFG_ECHO.c` BSD (TI) |
| `build/chroot/alsaleer.c` | stand-in for `libasound` under Amazon's service | MIT |
| `build/installer-test/` | plays `techo5-install` through in QEMU, with your own eMMC backup | GPL-2.0 |
| `tools/` | serial console, kexec loader, image and card scripts, updates over SSH, sound and microphone measurements | GPL-2.0 |

[COPYING](COPYING) is the text of the GPL, version 2.

The comments and the messages of the scripts are in German.

## Building

You need Docker, about 4 GB in it, and for the image Go 1.26 and Python 3. I build on a Mac with colima.

**1. Downloads** into `build/dl`. [SHA256SUMS](build/SHA256SUMS) has the checksums I built with:

- `linux-7.4-rc6.tar.gz`: https://git.kernel.org/torvalds/t/linux-7.4-rc6.tar.gz
- `busybox-1.37.0.tar.bz2`: https://busybox.net/downloads/busybox-1.37.0.tar.bz2
- `dsplink_linux_1_65_01_06.tar.gz`: https://software-dl.ti.com/dsps/dsps_public_sw/sdo_sb/targetcontent/DSPLink/1_65_01_06/exports/dsplink_linux_1_65_01_06.tar.gz

**2. U-Boot, kernel, modules**

```
bash build/all.sh
```

That builds the containers, fetches the U-Boot sources, and leaves everything in `build/out`. With another Docker context or volume:
`DOCKER="docker --context colima" VOLUME=my-volume bash build/all.sh`. The volume holds the unpacked sources, already patched;
for a clean build, use a new one.

**3. The image.** The two forks go side by side into `techo5/`, with the inputs and what the build above left:

```
git clone -b doppler https://github.com/denizkoekden/techo5-t560 techo5/techo5
git clone -b doppler https://github.com/denizkoekden/techo5-dot techo5/techo5-dot
python3 techo5/techo5/tools/fetch-inputs.py --device dot --dot techo5/techo5-dot --out techo5/techo5-dot/inputs
mkdir -p techo5/techo5-dot/build && cp -R build/out/doppler techo5/techo5-dot/build/
```

For Bluetooth, three more files go to `techo5/techo5-dot/build/doppler`: `hciattach` from Alpine's `bluez-deprecated` (armv7), and
`PS_ASIC.pst` and `RamPatch.txt` from `ar3k/1020201` in linux-firmware. The AirPlay 2 and Spotify Connect receivers are optional:
TECHO5's `build-shairport-sync.sh` (with `ARM_CPU=cortex_a8`) and `build-librespot.sh` build them. Then:

```
bash tools/doppler-image.sh
bash tools/doppler-karte.sh
```

`techo5/out/image/karte` then holds what goes on the card, except `MLO`. `doppler-karte.sh` needs `fdtput` (dtc) and `cpio`.

I built steps 1 and 2 from a fresh clone in an empty Docker volume. The modules and programs came out the same as the ones on my
unit, apart from debug information, build IDs and the date in BusyBox.

## Thanks

To André Hentschel for [echoroot](https://gitlab.com/AndreRH/echoroot), the U-Boot tree and the mainline device tree, and to the
author of [echoroot2026](https://github.com/pzbitskiy/echoroot2026) for the wiring notes and the 1-bit SD patch.

I wrote this with an AI assistant (Claude Code) and ran it on my own unit.
