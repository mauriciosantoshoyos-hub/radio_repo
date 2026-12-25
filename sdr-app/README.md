# Aerial

A desktop receiver for RTL-SDR Dongles: live Spectrum and Waterfall, click-to-tune, WFM with Stereo and RDS, NFM, AM, USB, LSB, CW, Squelch, Bookmarks, a Scanner, and IQ and audio recording. What it does and why: [spec.md](spec.md).

![Aerial with the Simulated Device](docs/aerial-dark.png)

Not yet tried with a real Dongle or built on Guix; everything was checked with the built-in Simulated Device.

## Run

```sh
./start.scm             # pulls the latest main, builds with Guix, starts Aerial (add --sim for the Simulated Device)
```

Recordings go to `exports/` in this folder (ignored by git) when started with `start.scm`.

Or build by hand:

```sh
guix shell -D -f guix.scm -- sh -c 'cmake -S . -B build && cmake --build build -j'
./build/aerial          # first Dongle, or the Simulated Device if none is plugged in
./build/aerial --sim    # Simulated Device for this run
```

## Install

```sh
guix package -f guix.scm      # gives `aerial` and a launcher entry
```

## Dongle access on Guix System

If Aerial says it has no permission to open the Dongle, let your user open it with a udev rule. Guix's `rtl-sdr` package already ships the rule (`rtl-sdr.rules`, which gives the `plugdev` group read and write access, mode 0660); you only switch it on.

1. In your system config (`config.scm`), add the rule to your services. `#:groups` also creates the `plugdev` group, which Guix doesn't have by default:

   ```scheme
   (use-package-modules radio)   ; at the top, for rtl-sdr

   (services
    (cons* (udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))
           %desktop-services))   ; or whatever your services list already is
   ```

2. Add `"plugdev"` to your user's `supplementary-groups`, next to `"dialout"`:

   ```scheme
   (supplementary-groups '("wheel" "netdev" "audio" "video" "dialout" "plugdev"))
   ```

3. Reconfigure, log out and back in (so the new group applies), then unplug the Dongle and plug it back in:

   ```sh
   sudo guix system reconfigure config.scm
   groups            # should now list plugdev
   ```

If Aerial then says the Dongle is **busy**, the kernel's DVB TV driver has it. Guix builds rtl-sdr to detach that driver by itself, so this is rare; if it happens, add this to the `operating-system` and reboot:

```scheme
(kernel-arguments (cons "modprobe.blacklist=dvb_usb_rtl28xxu" %default-kernel-arguments))
```

## Test

```sh
guix shell -D -f guix.scm -- sh -c 'cmake --build build -j && ./build/aerial_tests'
guix shell -D -f guix.scm xorg-server -- tools/smoke.sh build/aerial
```
