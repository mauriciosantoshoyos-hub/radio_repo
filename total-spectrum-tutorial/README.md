# Total Spectrum Tutorial

A hands-on radio course (waves, antennas, modulation, Wi-Fi 7, Bluetooth,
SDR) with interactive demos, quizzes, a lab notebook, and experiments for
the Baofeng UV-9G, Whistler WS1040 and an RTL-SDR. What it does and why:
[spec.md](spec.md).

## Start on Guix

    ./start.scm

Pulls the latest `main`, builds with the tools in `manifest.scm`, starts
`rtl_tcp` if an RTL-SDR is plugged in, and serves http://localhost:8087.
Sign in as `admin`; the first password is in
`~/.config/total-spectrum-tutorial/admin-password`.

### RTL-SDR on Guix System (once)

Let your user open the dongle and keep the TV driver off it, in your system
configuration, then `sudo guix system reconfigure` and reboot:

    (kernel-arguments (cons "modprobe.blacklist=dvb_usb_rtl28xxu" %default-kernel-arguments))
    ;; add to your (services ...) list:
    (udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))
    ;; and add "plugdev" to your user's supplementary-groups

Without a dongle the Spectrum Lab's demo band still works.

## Develop and test

    guix shell -m manifest.scm
    ./ctl check                 # core checksums, UI build, gofmt, vet, Go tests
    (cd web && npm test && npm run check:render)
    ./ctl dev                   # live reload on http://localhost:5173

## Deploy

`./ctl deploy` (podman) or AppManager with `appmanager.json`; see spec.md,
"Accounts and deployment".
