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

In your system config, then `sudo guix system reconfigure`:

```scheme
(udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))
;; add "plugdev" to your user's supplementary-groups
;; if Aerial says the Dongle is busy, the DVB TV driver has it:
(kernel-arguments (cons "modprobe.blacklist=dvb_usb_rtl28xxu" %default-kernel-arguments))
```

## Test

```sh
guix shell -D -f guix.scm -- sh -c 'cmake --build build -j && ./build/aerial_tests'
guix shell -D -f guix.scm xorg-server -- tools/smoke.sh build/aerial
```
