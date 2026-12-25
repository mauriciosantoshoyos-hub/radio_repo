# Aerial

A desktop receiver for RTL-SDR Dongles: live Spectrum and Waterfall, click-to-tune, WFM with Stereo and RDS, NFM, AM, USB, LSB, CW, Squelch, Bookmarks, a Scanner, and IQ and audio recording. What it does and why: [spec.md](spec.md).

![Aerial with the Simulated Device](docs/aerial-dark.png)

Not yet tried with a real Dongle or built on Guix; everything was checked with the built-in Simulated Device.

## Run

```sh
./start.scm             # pulls the latest main, builds with Guix, starts Aerial (add --sim for the Simulated Device)
```

Recordings go to `exports/` in this folder (ignored by git) when started with `start.scm`.

To get around, use the **Bands** buttons (AM Radio and FM Radio are there too), or drag the frequency slider along the bottom of the window. The slider covers everything the Dongle can hear, with the Bands marked in color; click a Band's name on it to jump there. To zoom the slider, turn the mouse wheel over it; drag with the right (or middle) mouse button to slide along. Double-click a Band's name to zoom to it, **Band** zooms to the band you're in, and **All** shows everything again. Aerial remembers the zoom. Clicking or dragging on the spectrum, the waterfall or the slider tunes to the nearest **Step** (shown under the Mode buttons); hold **Shift** while you click or drag to put the marker exactly where the mouse is, for a signal that sits between channels. AM Radio uses the Dongle's direct sampling mode, which not every Dongle has (the RTL-SDR Blog V3 does); if AM Radio stays silent, that's the likely reason.

Sound goes to your desktop's default output. To use another one (headphones, a USB audio interface), pick it in the dropdown under **Volume**; Aerial remembers it.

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

On Linux, a USB device belongs to root until a **udev rule** says who else may use it. If Aerial says *"No permission to open the Dongle"*, your user isn't allowed yet. Guix already ships the right rule inside its `rtl-sdr` package; it gives the group `plugdev` access. These steps switch that rule on and put you in that group. It takes about 10 minutes, most of it waiting for step 6.

### 1. Find your system config

Guix System is set up from one file, usually **`/etc/config.scm`**. Check it's there:

```sh
ls -l /etc/config.scm
```

If it isn't, look in your home folder or wherever you keep it; the file you last ran `guix system reconfigure` on is the one. Make a backup copy first, so you can always go back:

```sh
sudo cp /etc/config.scm /etc/config.scm.bak
```

### 2. Open it as root

It belongs to root, so open it with root rights. In Emacs (the file opens as root through TRAMP):

```
C-x C-f /sudo::/etc/config.scm RET
```

Or in a terminal editor: `sudo nano /etc/config.scm`.

The file is one big `(operating-system …)` form. You will change three places in it.

### 3. Load the radio packages (top of the file)

Near the top there are lines starting with `(use-modules`, `(use-service-modules` and maybe `(use-package-modules`.

- If there is a `(use-package-modules …)` line, add `radio` inside it:

  ```scheme
  ;; before
  (use-package-modules certs)
  ;; after
  (use-package-modules certs radio)
  ```

- If there is none, add this new line right after the `(use-modules …)` line:

  ```scheme
  (use-package-modules radio)
  ```

### 4. Add yourself to the `plugdev` group (the `users` part)

Find the `(users …)` part and your own `(user-account …)` inside it. It has a `supplementary-groups` line. Add `"plugdev"` to that list (keep everything already there):

```scheme
;; before
(supplementary-groups '("wheel" "netdev" "audio" "video" "dialout"))
;; after
(supplementary-groups '("wheel" "netdev" "audio" "video" "dialout" "plugdev"))
```

Guix doesn't have a `plugdev` group by default. You don't need to make it yourself: step 5 creates it.

### 5. Switch on the rule (the `services` part)

Find the `(services …)` part. It usually ends with `%desktop-services` (or `%base-services`). Add one line, `(udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))`, to the list in front of it. `#:groups` is what creates the `plugdev` group. How you add it depends on how your file is written:

- **It uses `append` and `list`** (what the Guix installer writes):

  ```scheme
  ;; before
  (services
   (append (list (service gnome-desktop-service-type)
                 (set-xorg-configuration
                  (xorg-configuration (keyboard-layout keyboard-layout))))
           %desktop-services))
  ;; after: one new line inside (list …)
  (services
   (append (list (service gnome-desktop-service-type)
                 (set-xorg-configuration
                  (xorg-configuration (keyboard-layout keyboard-layout)))
                 (udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev")))
           %desktop-services))
  ```

- **It uses `cons*`:** put the line before `%desktop-services`:

  ```scheme
  (services
   (cons* (udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))
          ;; …your other services…
          %desktop-services))
  ```

- **It is just `(services %desktop-services)`:** change it to:

  ```scheme
  (services
   (cons (udev-rules-service 'rtl-sdr rtl-sdr #:groups '("plugdev"))
         %desktop-services))
  ```

Every `(` needs its `)`: in Emacs, put the cursor after a closing bracket and the matching opening one lights up. Save the file (Emacs: `C-x C-s`; nano: `Ctrl+O`, Enter, `Ctrl+X`).

### 6. Apply it

```sh
sudo guix system reconfigure /etc/config.scm
```

This builds the new system and can take a while. If it stops with an error, it names a line in config.scm: usually a missing `)` or a typo. Fix it and run the command again; nothing changed until it finishes.

### 7. Log out and back in, then replug

A new group only applies to new logins, so log out of your desktop and log back in (or reboot). Then unplug the Dongle and plug it back in, so the rule is applied to it.

Check it worked:

```sh
groups              # the list should now include plugdev
rtl_test -t         # should find the Dongle without a permission error (Ctrl+C to stop)
```

(`rtl_test` comes with rtl-sdr; run it as `guix shell rtl-sdr -- rtl_test -t` if it isn't installed.)

### If Aerial says the Dongle is busy

Then the kernel's TV driver grabbed it. Guix builds rtl-sdr to push that driver off by itself, so this is rare. If it happens, add this line inside `(operating-system …)` (for example under the `(bootloader …)` part), run step 6 again, and reboot:

```scheme
(kernel-arguments (cons "modprobe.blacklist=dvb_usb_rtl28xxu" %default-kernel-arguments))
```

### Going back

To undo everything, copy the backup back and reconfigure: `sudo cp /etc/config.scm.bak /etc/config.scm`, then step 6. Or pick an older system generation from the boot menu.

## Test

```sh
guix shell -D -f guix.scm -- sh -c 'cmake --build build -j && ./build/aerial_tests'
guix shell -D -f guix.scm xorg-server -- tools/smoke.sh build/aerial
guix shell -D -f guix.scm xorg-server -- tools/check_ids.sh build/aerial   # fails if two widgets share an ID
```
