# Aerial: Spec v1.0

## 1. Goal

Aerial is a desktop receiver for an RTL-SDR USB Dongle. It shows the radio spectrum live, lets you tune by clicking what you see, and plays what you tuned to through the speakers. Every radio feature (tuning, Gain, Modes, Squelch, RDS, Bookmarks, the Scanner and recording) has its own clearly marked place on screen, so you can see what the radio is doing at a glance.

## 2. Principle

**What you see is what you hear.** The VFO band drawn on the Spectrum is exactly the slice of radio being played. Every setting that changes the sound or the picture is on screen, labeled, with its current value showing. Nothing important hides in a menu.

## 3. Scope

- **Platform:** Linux on X11 (the user runs Guix System with i3). Built as a Guix package. Other Linux desktops should work but aren't tested.
- **Starting:** `./start.scm` pulls the latest main, builds the Guix package from `guix.scm`, sets `AERIAL_EXPORT_DIR` to the checkout's `sdr-app/exports`, and starts Aerial, passing on its arguments. If the package build fails it builds with CMake inside `guix shell -D -f guix.scm` instead.
- **Hardware:** any RTL2832U Dongle that librtlsdr supports (R820T/R828D tuners are the reference). Receive only, about 24 MHz to 1766 MHz, plus 0.5 to 28.8 MHz with Direct Sampling on Dongles that support it.
- **Simulated Device:** always available, so the app runs and is tested with no hardware.
- **Out of scope:** transmitting, digital-voice decoders (DMR, P25), ADS-B or pager decoding, network (rtl_tcp) sources, plugins, Wayland-specific features.
- **License:** GPL-3.0-or-later (librtlsdr is GPL-2.0-or-later). Vendored Dear ImGui is MIT. Fonts: Roboto (Apache-2.0), Cousine (OFL-1.1).

## 4. Architecture

One program, `aerial`, written in C++23. Four threads:

| Thread | Owns | Does |
|---|---|---|
| UI (main) | GLFW window, OpenGL, Dear ImGui, the Waterfall texture | Draws, turns clicks into Commands, saves Settings and Bookmarks |
| Source | the Device handle (librtlsdr or Simulated Device) | Reads Sample Blocks, applies Device settings, reports Device Status |
| DSP | the DSP Chain state, open recordings | Spectrum frames, demodulation, Squelch, meters, RDS, writes recordings |
| Audio | the PulseAudio stream | Plays Audio Blocks |

- Threads talk only through small locked queues and one locked **Snapshot** (latest Spectrum frame, meters, RDS, Device Status). The UI never touches the Device or DSP state directly.
- **Functional core:** everything under `src/core/` is pure: frequency parsing, Bands, FFT, filters, demodulators, RDS, Squelch, the Scanner state machine, the View math, Colormaps, Settings and Bookmarks encode/decode, file naming, WAV headers, log rotation planning, and the Simulated Device's signal synthesis. Each DSP block is a value: `step(state, input, config) -> {new_state, output}`.
- **Thin shell:** `src/shell/` (Device, audio, files, logger, Engine threads) and `src/ui/` (drawing). Each frame the UI copies Settings and UI state into drafts; drawing functions read a read-only frame model, edit the drafts, and list Actions (Start, Record, Bookmark changes…); the shell compares the drafts and applies everything at the end of the frame.
- **Libraries:** GLFW 3, OpenGL 3.3, Dear ImGui 1.92 (vendored), librtlsdr (optional at build time; without it only the Simulated Device exists), libpulse-simple, nlohmann-json (header only). The FFT is our own radix-2 code, so it is pure, tested and needs no extra library.
- **Skills the code follows:** coding-style, logging, guix.

## 5. Features

### 5.1 Device

- The Source panel lists every Dongle (index, name, serial) plus **Simulated Device** at the bottom. The list refreshes when you open the picker.
- **Start/Stop** is one big button in the top bar: green "Start" when stopped, red "Stop" while Streaming.
- First launch picks the first Dongle; if none is plugged in, it picks the Simulated Device and says so in a banner.
- `aerial --sim` uses the Simulated Device for one run without changing the saved Device.
- **Device Status** shows as a colored pill in the Status Bar: Stopped (gray), Streaming (green), Error (red, with the reason).
- Open fails (busy, no permission, missing): Error pill and a banner with the reason and a hint (no permission and busy point to the README section "Dongle access on Guix System", which switches on Guix's rtl-sdr udev rule for the plugdev group and, if needed, blacklists dvb_usb_rtl28xxu). Nothing crashes.
- Unplugged while Streaming: Error "Device lost". Audio goes silent, the Waterfall stops, Start tries again.
- **Dropped Samples:** if the DSP thread falls behind, the oldest Sample Blocks are dropped and the Status Bar counts them, in amber.

### 5.2 Tuning

- **Frequency Readout:** the VFO Frequency in large digits, grouped `GHz.MHz.kHz.Hz` (for example `0.100.100.000`). Leading zeros are dimmed.
  - Mouse wheel over a digit, or click its top or bottom half, steps that digit up or down. Carries and borrows ripple.
  - Under it: the Band name the VFO is in (or "No band"), the Center Frequency, and the current Mode.
- **Go to box:** accepts `101.1M`, `101.1 MHz`, `162550k`, `1.09G`, `7200000`. A bare number below 30000 is read as kHz; otherwise as Hz. Out of range or unreadable input turns the box red with the reason, and nothing changes.
- **Step:** a dropdown (10 Hz to 1 MHz). Arrow keys Left/Right move the VFO by one Step when the Spectrum has focus. Clicking or dragging on the Spectrum, Waterfall or Frequency Slider snaps to the Step; holding Shift skips the snap and tunes to the exact frequency under the mouse (to 1 Hz). The hover readout says so.
- **Retune rule:** when the VFO would leave the middle 90% of the Sample Rate, the Center Frequency moves to the VFO. Inside that, only the VFO moves (no hardware retune, no gap in sound).
- **Range:** 24 MHz to 1766 MHz normally; 0.5 MHz to 28.8 MHz with Direct Sampling. Out-of-range requests are refused with a message.
- **Bands:** a grid of colored Band chips (AM Radio, FM Radio, Air, NOAA Weather, Marine VHF, 2 m Ham, 70 cm Ham, GMRS/FRS, MURS, PMR446, ISM 433, CB, 10 m Ham, Shortwave). Clicking one tunes to its default frequency with its Mode, Bandwidth and Step, and switches Direct Sampling on (Q branch) for AM Radio and Shortwave and off for the rest. AM Radio is 530 to 1700 kHz in 10 kHz steps; FM Radio is 87.5 to 108 MHz in 200 kHz steps on the US odd-tenth channels (88.1, 88.3 …). Bands are also drawn as a thin colored strip above the Spectrum.
- **Frequency Slider:** a slim strip across the bottom of the window, under the Waterfall, covering the whole range from 0.5 MHz to 1766 MHz on a log scale (each tenfold step is the same width).
  - Bands are colored segments in their chip colors, with their names above; names that would overlap move to a second row or are left out (the segment still shows its name in a tooltip). Ticks at 1, 3, 10, 30, 100, 300 MHz and 1 GHz.
  - A handle marks the VFO Frequency and follows it however it changes.
  - Press or drag on the track to retune live; the frequency snaps to the Step, counted from the Band's default so channel grids are kept. Below 24 MHz Direct Sampling (Q) switches on; above 28.8 MHz it switches off; in between it stays as it is. Clicking a Band name does the same as its chip.
  - **Zoom:** the mouse wheel over the track zooms in or out around the mouse, down to 2 MHz wide; a right or middle drag pans. **All** at the right end shows the whole range again, **Band** zooms to the Band the VFO is in, and double-clicking a Band name zooms to that Band. Ticks adapt: 1-3-10 steps across decades, then 1-2-5, then evenly spaced round numbers. When the VFO changes elsewhere and leaves the view, the view moves to keep it in the middle; while it is outside (after a pan) an arrow at the edge points to it. The zoom is saved.
  - Hovering shows the frequency and Band under the mouse.

### 5.3 Gain and Device settings

- **Gain:** a slider that snaps to the tuner's real Gain steps, showing dB. Disabled (grayed, with "Tuner AGC on") while Tuner AGC is on.
- **Tuner AGC** and **RTL AGC** are separate toggles, each with a one-line tooltip saying what it does.
- **PPM:** −200 to +200, applied live.
- **Sample Rate:** 0.25, 1.024, 1.4, 1.8, 1.92, 2.048, 2.4, 2.56, 2.88, 3.2 MS/s. Default 2.4. Rates above 2.56 show "may drop samples" in amber.
- **Direct Sampling:** Off, I branch, Q branch. Turning it on changes the allowed range; if the VFO is outside the new range it moves to the nearest allowed frequency.
- **Bias Tee:** toggle, with a warning tooltip ("powers an LNA through the antenna jack; don't short it"). Dongles without it report an error, shown as a banner.
- **Offset Tuning:** toggle, for E4000 tuners only; others show it disabled.
- **DC Removal:** toggle (on by default). Removes the Dongle's spike at the Center Frequency.
- A setting the Dongle refuses shows a banner with the reason and the control snaps back to what the Dongle reports.

### 5.4 Spectrum

- Live power in dBFS across the Sample Rate, filled under the curve.
- **Averaging** (0 to 0.95), **Peak Hold** (toggle, with a Reset button; peak line drawn in amber), **FFT Size** (1024 to 16384), **dB range** (top and bottom) with an **Auto Range** button that sets it from the Noise Floor and the highest peak.
- **Noise Floor** drawn as a dashed line, with its value.
- **VFO band:** the Passband shaded in the Mode's color, a solid center line, and two edge handles. Drag the band to tune; drag an edge to change Bandwidth.
- **Click** anywhere to tune there (snapped to the Step). **Wheel** zooms around the mouse. **Right-drag** pans. **Double-click** resets the View. A small View bar shows how far you are zoomed.
- **Hover readout:** frequency and level under the mouse, and the Bookmark name if you're on one.
- **Bookmark flags** at the top edge, in their group color. Click a flag to tune to it.
- Frequency labels under the plot use round steps that never overlap.

### 5.5 Waterfall

- Under the Spectrum, sharing its frequency axis and View. Newest line at the top.
- **Colormap:** Ocean, Fire, Turbo-style, Gray. Shown as a small color bar with its dB range.
- **Speed:** lines per second (5 to 60).
- Changing Colormap or dB range recolors the whole visible history, not only new lines.
- A hardware retune or a new Sample Rate clears the history, because old lines would show the wrong frequencies. Moving only the VFO keeps it.
- A small color bar in the left margin shows the Colormap with its top and bottom dB.

### 5.6 Modes and demodulation

| Mode | Default Bandwidth | Notes |
|---|---|---|
| WFM | 200 kHz | Stereo when a Pilot is found, RDS, De-emphasis 75 µs (50 µs selectable) |
| NFM | 12.5 kHz | De-emphasis off by default |
| AM | 10 kHz | envelope detector with slow AGC |
| USB | 2.8 kHz | upper sideband |
| LSB | 2.8 kHz | lower sideband |
| CW | 500 Hz | tone at 700 Hz |

- Modes are big chips in the top bar, each in its own color. That same color shades the VFO band.
- **Bandwidth:** slider plus the edge handles. Limits per Mode (WFM 50–250 kHz, NFM 3–25 kHz, AM 2–20 kHz, SSB 0.5–4 kHz, CW 100–2000 Hz).
- **Volume** 0–100% and **Mute**, in the top bar.
- **Sound output** dropdown under the Volume: "System default" first (whatever the desktop's sound settings pick), then every PulseAudio/PipeWire output by its readable name. Picking one switches at once without stopping the stream. The list is asked for every 2 s, so outputs plugged in or removed show up. The choice is saved (`audio_output`); if that output isn't connected (at launch or later), sound plays through the System default, a banner says so once, and it switches back by itself when the output returns. If the chosen output refuses to open, the System default is used.
- **Stereo** lights a green "STEREO" pill when the Pilot is locked; a **Force Mono** toggle sits beside it.
- Audio runs at 48 kHz. No audio output (no PulseAudio): the DSP chain still runs, meters still move, and a gray "No audio" pill shows with the reason.

### 5.7 RDS (WFM only)

- An RDS strip under the top bar shows: Station name (PS) large, RadioText (RT) under it, PI code, Program Type (PTY, US RBDS names), TP/TA flags, and a sync light (green when groups are decoding, gray otherwise).
- It clears when you tune to another station.
- Hidden when the Mode isn't WFM.

### 5.8 Meters

- **Signal meter** in the top bar: a bar from −120 to 0 dBFS, colored by SNR (red under 6 dB, amber under 15 dB, green above), with the Squelch level marked as a tick.
- Numbers beside it: Signal Level (dBFS in the Passband), Noise Floor, SNR.
- These come from the Spectrum: Signal Level is the sum of the bins inside the Passband divided by the window's noise bandwidth (about 2 bins for Blackman-Harris), so a carrier reads its true power; noise is the Noise Floor (20th percentile of all bins) times the number of bins, divided the same way.

### 5.9 Squelch

- **Squelch** slider (−120 to 0 dBFS) with an **Auto** button that sets it 6 dB above the noise in the Passband. Off is the slider's far left.
- A light in the top bar: "OPEN" green when sound passes, "CLOSED" gray when it's muted.
- 2 dB hysteresis, so it doesn't flutter.

### 5.10 Bookmarks

- A list with name, frequency, Mode and group color. Click to tune. Edit and delete buttons per row. A search box filters by name or frequency.
- **Add bookmark** saves the VFO Frequency, Mode and Bandwidth, named from the RDS PS if there is one, otherwise from the Band.
- Groups: free text, each with a color from a fixed palette.
- Saved to `bookmarks.json` on every change (atomic write). Corrupt file: it's renamed to `YYYY-MM-DDTHHMMSS-bookmarks.json.bak`, the list starts empty, and a banner says so.

### 5.11 Scanner

- Two sources: **Bookmarks** (all, or one group) and **Range** (start, stop, step, Mode).
- **Start/Stop Scan.** While scanning, the panel shows the current channel and state: Tuning, Listening, Holding.
- Each channel: wait the **Settle** time (80 ms after a hardware retune, 20 ms if only the VFO moved), then listen for the **Dwell** (default 150 ms). Squelch open: **Hold** while it stays open, then keep holding for the **Hang** (default 2 s) before moving on.
- **Skip** button moves on now. **Lockout** removes the current channel for this scan session; locked-out channels are listed with an undo.
- Squelch off (slider far left) while starting a scan: the scan refuses to start and says "Set the Squelch first" with an Auto button.
- Empty scan list: Start is disabled with the reason as tooltip.

### 5.12 Recording

- **Record IQ** and **Record Audio** buttons, each with a red dot and elapsed time and size while running.
- IQ: WAV, 2 channels, 16-bit, at the Sample Rate. Audio: WAV, 1 or 2 channels, 16-bit, 48 kHz. The WAV header is fixed up on stop.
- File names: `YYYY-MM-DDTHHMMSS-iq-100.100MHz.wav` and `YYYY-MM-DDTHHMMSS-audio-100.100MHz-WFM.wav`. Same second: `-2`, `-3` after the timestamp.
- Folder: the setting `recordings_dir`, created on first use. Its default, `~/aerial-recordings/`, gives way to `$AERIAL_EXPORT_DIR`, which start.scm sets to `<checkout>/sdr-app/exports/` (ignored by git). A folder the user chose is always kept. An **Open folder** button.
- Disk full or write error: recording stops, keeps what it wrote (header fixed), and a banner says why.
- IQ recordings stop by themselves at 4 GB (WAV's limit) and start a new file.

### 5.13 Appearance

- **Theme:** an explicit Light / Dark choice, remembered.
- **Font size:** A− and A+ buttons in 1 pt steps (7 to 24 pt), and Reset (11 pt), remembered.
- **DPI-aware:** uses the monitor's content scale (X11 `Xft.dpi`), and updates when the window moves to another monitor.
- Layout: top bar (Start, Frequency Readout, Modes, Signal meter, Squelch and Stereo lights, Volume, Record), left sidebar of colored collapsible cards (Source, Gain, Bands, Radio, Bookmarks, Scanner, Display, Recording, Appearance; the last four start closed), the RDS strip in WFM, the Spectrum and Waterfall filling the rest, and a Status Bar at the bottom. The sidebar can be resized by dragging its edge.
- Every control has a one-line tooltip saying what it does.

### 5.14 Simulated Device

Generates a believable band so every feature can be seen without hardware:

| Frequency | Signal |
|---|---|
| 100.1 MHz | WFM stereo music with RDS (PS `AERIAL`, RT "Simulated station - Aerial SDR", PI 0x1234, PTY Rock) |
| 98.5 MHz | WFM mono, weaker |
| 119.1 MHz | AM voice-like tones |
| 144.05 MHz | CW beacon sending `CQ AERIAL` |
| 146.52 MHz | NFM tone bursts (3 s on, 2 s off), for Squelch and the Scanner |
| 162.55 MHz | NFM voice-like tones |
| 28.4 MHz | USB two-tone |
| 433.92 MHz | OOK bursts |
| 9.65 MHz | AM shortwave station (Direct Sampling only) |

- Noise floor, Gain steps (the R820T list), clipping at full scale and 8-bit quantization are imitated, so Gain behaves like a real Dongle.
- Only signals inside the Sample Rate are made, so it stays cheap.

### 5.15 First launch

- No settings file: defaults (VFO 100.1 MHz, WFM, 2.4 MS/s, Gain 29.7 dB, Dark theme, 11 pt), the Simulated Device if no Dongle is found, and a one-line welcome in the Status Bar: "Press Start to listen."

## 6. Settings and saved files

All under XDG paths:

| File | Where | Format |
|---|---|---|
| `settings.json` | `$XDG_CONFIG_HOME/aerial/` (default `~/.config/aerial/`) | JSON, below |
| `bookmarks.json` | same folder | JSON array of Bookmarks |
| `aerial.log` + backups | `$XDG_STATE_HOME/aerial/` (default `~/.local/state/aerial/`) | JSON lines |
| recordings | `recordings_dir`, or `<checkout>/sdr-app/exports/` when started by start.scm and the setting is the default | WAV |

`settings.json` fields (unknown fields ignored; a bad value falls back to its default and logs `config.rejected` with the field name):

| Field | Default | Range |
|---|---|---|
| `version` | 1 | |
| `device_serial` | "" | "" means first Dongle, "sim" means Simulated Device |
| `vfo_hz` | 100100000 | 500000–1766000000 |
| `center_hz` | 100100000 | same |
| `mode` | "WFM" | WFM, NFM, AM, USB, LSB, CW |
| `bandwidth_hz` | per Mode | per Mode limits |
| `step_hz` | 100000 | 10–1000000 |
| `sample_rate_hz` | 2400000 | the list in 5.3 |
| `gain_tenth_db` | 297 | tuner steps |
| `tuner_agc`, `rtl_agc`, `bias_tee`, `offset_tuning` | false | |
| `dc_removal` | true | |
| `direct_sampling` | "off" | off, i, q |
| `ppm` | 0 | −200–200 |
| `volume_pct` | 60 | 0–100 |
| `muted` | false | |
| `squelch_dbfs` | −120 | −120–0 (−120 is off) |
| `deemphasis_us` | 75 | 50, 75 |
| `force_mono` | false | |
| `fft_size` | 4096 | 1024–16384, power of two |
| `averaging` | 0.6 | 0–0.95 |
| `db_top`, `db_bottom` | −10, −110 | top − bottom ≥ 10 |
| `waterfall_lines_per_s` | 25 | 5–60 |
| `colormap` | "ocean" | ocean, fire, turbo, gray |
| `theme` | "dark" | light, dark |
| `font_size_pt` | 11 | 7–24 |
| `sidebar_px` | 340 | 240–700 (unscaled pixels) |
| `slider_low_hz`, `slider_high_hz` | 500000, 1766000000 | the Frequency Slider's zoom; each in the tuning range, at least 2 MHz apart, else both fall back |
| `recordings_dir` | "~/aerial-recordings" | |
| `audio_output` | "" | a sink name; "" = System default |
| `scan_dwell_ms`, `scan_hang_ms` | 150, 2000 | 50–5000, 0–30000 |
| `log_debug` | false | |

- Saved atomically (write `settings.json.tmp`, then rename) half a second after the last change, and on exit.
- Corrupt file: renamed to `YYYY-MM-DDTHHMMSS-settings.json.bak`, defaults used, banner shown.
- Read-only config folder: the app runs, a banner says settings won't be saved.

## 7. Logging

Follows the logging skill. Aerial is the only program, so it owns cleanup.

- `$XDG_STATE_HOME/aerial/aerial.log`, folder 0700, files 0600. JSON lines with `t`, `lvl`, `src` (`aerial`), `ev`, `msg`.
- Limits: 5 MB per file, 10 days, 20 backups, 50 MB folder. Backups `YYYY-MM-DDTHHMMSS-aerial.log`.
- Size estimate: normal use about 200 lines a day (30 KB); heavy debug about 50,000 lines a day (7.5 MB), so 10 days of debug is 75 MB, trimmed by the 20-backup and 50 MB caps. 50 MB holds about two weeks of normal use many times over.
- Cleanup at startup, after each rotation, and hourly.
- **Halt:** if cleanup can't get under the cap, streaming, recordings and the Scanner stop, Start is refused, a red banner says "Logs are full. Please troubleshoot." with the folder path, Open Folder and Retry buttons, and the Status Bar shows a red "Halted" pill. It retries every 60 s. (A desktop notification is parked: Aerial is always on screen when it halts.)
- Privacy: tuned frequencies are logged at debug only (needed to debug tuning). Never logged: RDS text, Bookmark names, audio or IQ data.

| Event | Level | When |
|---|---|---|
| `app.start`, `app.stop` | info | with version and reason |
| `config.accepted`, `config.rejected` | info / warn | settings and bookmarks load |
| `device.opened`, `device.open_failed`, `device.lost`, `device.setting_failed` | info / error | |
| `stream.started`, `stream.stopped`, `stream.dropped` | info / warn | dropped is logged at most once a minute with a count |
| `audio.opened`, `audio.unavailable` | info / warn | |
| `record.started`, `record.stopped`, `record.failed` | info / error | |
| `tune.changed` | debug | |
| `log.rotated`, `log.cleanup` | debug | |
| `log.resumed` | info | cleanup worked after a Halt (nothing can be written while Halted) |
| `panic.recovered` | error | |

## 8. Tests

Pure core, run with `ctest`. Every edge case named above has a test:

- **Frequency:** parse every Go-to form, units and spaces, bare kHz rule, bad input, out of range, Direct Sampling range; format groups; digit step with carry/borrow and clamping.
- **Bands:** lookup at edges, outside all Bands, every Band's default inside itself; AM Radio turns Direct Sampling on with AM and 10 kHz steps, FM Radio turns it off with WFM and 200 kHz steps.
- **Shift tuning:** without Shift a click snaps to the Step, with Shift it lands on the exact frequency, on the Spectrum and the Frequency Slider (Direct Sampling still switches).
- **Slider zoom:** the whole view matches the unzoomed mapping, zoom keeps the frequency under the mouse, stops at 2 MHz and at the ends, panning stops at the ends, fit a Band (a narrow one gets the narrowest view), center on a frequency, ticks fit the zoom; the zoom round-trips through settings and a bad one falls back.
- **Frequency Slider:** ends map to 0 and 1 and outside clamps, position↔frequency round trip and order, equal width per tenfold step, snapping from an anchor (FM stays on odd tenths), the tick list, tuning anywhere switches Direct Sampling on below 24 MHz, off above 28.8 MHz and keeps it in between.
- **Retune rule:** inside 90% moves only the VFO; outside recenters.
- **FFT:** impulse, single tone lands in the right bin, Parseval, power-of-two check.
- **Spectrum:** dBFS of a full-scale tone ≈ 0, averaging, Peak Hold and reset, Noise Floor percentile, Signal Level and SNR, column reduction keeps peaks.
- **Filters:** FIR lowpass passes and stops, decimator rate, state carries across blocks (two halves equal one whole), DC blocker removes DC, De-emphasis response.
- **Demodulators:** FM tone recovered at the right pitch, AM tone, USB keeps upper and rejects lower, LSB the reverse, CW tone at 700 Hz, WFM stereo separates left and right, Pilot lock.
- **RDS:** checkword and syndrome, encode→decode round trip of PS, RT, PI, PTY; bit errors don't crash and don't produce wrong PS.
- **Squelch:** opens above, closes below, hysteresis, off.
- **Scanner:** settle, dwell, hold, hang, skip, lockout, empty list, Squelch off refuses, VFO-only move inside the band.
- **View:** pixel↔frequency round trip, zoom around a point, pan clamps, nice tick steps.
- **Colormap:** ends, and brightness rises for Ocean, Fire and Gray (Turbo is a hue map and isn't meant to).
- **Settings/Bookmarks:** round trip, defaults, every bad value falls back, corrupt JSON gives an error value.
- **Sound output:** the saved output is used when listed; System default when it isn't (with a fallback flag), when nothing is saved, and the saved one tried as is before the first list; dropdown labels (readable name, System default, "(not connected)"); `audio_output` round trip.
- **Naming:** timestamp-first names, `-2` collisions, sort order.
- **WAV:** header bytes and fix-up sizes.
- **Logging:** line format, rotation names, each limit alone and all together, live file never deleted, halt when deletions fail.
- **End to end:** the Simulated Device at 100.1 MHz through the whole DSP Chain gives Stereo, audio with the right tones, and RDS PS `AERIAL`.
- **Shell (light):** atomic writes and corrupt-file backup, WAV header fix-up, the logger's rotation and folder cap in a real temporary folder; the app starts under Xvfb with the Simulated Device and exits cleanly on SIGTERM (`tools/smoke.sh`); `aerial --check-ids` (`tools/check_ids.sh`) draws every card open, then again in WFM with the Scanner's Range fields, and fails if two widgets share an ID in a frame (Dear ImGui's "conflicting ID" error, which it only shows under the mouse). The Halt path is checked by hand (it needs a folder the logger can't clean).

## 9. Milestones

1. **v1.0 (this):** everything in section 5.
2. **v1.1:** IQ file playback as a Source, Guix Home launcher service if wanted.

## 10. Parked

- IQ file playback (play a recorded IQ WAV as if it were a Dongle).
- rtl_tcp network source.
- RDS clock time (group 4A) and alternative frequencies.
- ADS-B and pager decoders.
- A desktop notification when logging Halts.
- Frequency-calibration helper (find PPM from a known station).

## 11. Open questions

None right now.

## 12. Decided here (you can overrule)

- Name **Aerial**, C++23 with Dear ImGui, GLFW and OpenGL 3.3, to match the synth app's toolkit.
- Own FFT instead of FFTW: fewer dependencies, pure and tested; fast enough for 16384 points at 60 frames a second.
- PulseAudio simple API for sound (works with PipeWire's PulseAudio layer); the full libpulse API only to list outputs, polled every 2 s rather than subscribed, to keep it simple and safe.
- WAV for both IQ and audio recordings, so any audio tool or SDR app can open them.
- US RBDS Program Type names.
- Recordings go to the checkout's ignored `sdr-app/exports/` when started by start.scm, else `~/aerial-recordings/`.
- The Waterfall clears on a hardware retune.
- The Simulated Device paces itself to real time, so everything behaves as with a Dongle.
- Ctrl+C or SIGTERM closes Aerial cleanly (recordings finalized, settings saved).
- Default 2.4 MS/s, WFM at 100.1 MHz (the Simulated Device's station).
- The VFO stays where you put it; the hardware only retunes when the VFO nears the edge.
- No RDS text or recording contents in logs; tuned frequencies only at debug.

## 13. Glossary

- **Sound Output:** a PulseAudio/PipeWire sink Aerial plays through; "System default" lets the desktop choose.

- **Dongle:** an RTL-SDR USB receiver.
- **Exports Folder:** the checkout's ignored `sdr-app/exports/`, where recordings go when Aerial is started by start.scm.
- **Device:** whatever supplies samples: a Dongle or the Simulated Device.
- **Simulated Device:** a built-in fake Dongle that makes test signals.
- **Device Status:** Stopped, Streaming or Error.
- **Sample Rate:** how many complex samples per second the Device delivers; also the width of spectrum you see.
- **Sample Block:** one chunk of samples read from the Device.
- **Dropped Samples:** Sample Blocks thrown away because processing fell behind.
- **Center Frequency:** where the Dongle's hardware is tuned; the middle of the Spectrum.
- **VFO:** the receiver inside the Sample Rate that you listen to.
- **VFO Frequency:** the frequency the VFO is on; the big Frequency Readout.
- **Frequency Readout:** the large digit display of the VFO Frequency.
- **Frequency Slider:** the strip along the bottom showing the whole tunable range with the Bands; drag it to retune.
- **Step:** how far one tuning step moves the VFO.
- **Band:** a named frequency range with a default Mode, Bandwidth and Step.
- **Mode:** how the signal is turned into sound: WFM, NFM, AM, USB, LSB or CW.
- **Bandwidth:** how wide a slice the VFO passes.
- **Passband:** the frequency range from VFO Frequency minus to plus half the Bandwidth (shifted for USB, LSB and CW).
- **Gain:** the tuner's amplification in dB.
- **Tuner AGC:** the tuner chip choosing its own Gain.
- **RTL AGC:** the RTL2832's own digital gain control.
- **PPM:** the frequency correction for the Dongle's crystal, in parts per million.
- **Direct Sampling:** feeding the antenna straight to the ADC to hear 0.5–28.8 MHz.
- **Bias Tee:** the Dongle sending power up the antenna cable for an LNA.
- **Offset Tuning:** an E4000 trick that moves the tuner slightly off to avoid the center spike.
- **DC Removal:** filtering out the spike at the Center Frequency.
- **dBFS:** decibels relative to the Dongle's full scale; 0 is the loudest it can measure.
- **Spectrum:** the live graph of power against frequency.
- **Waterfall:** the scrolling color history of the Spectrum.
- **FFT Size:** how many points the Spectrum has; bigger is finer but slower.
- **Averaging:** smoothing of the Spectrum over time.
- **Peak Hold:** the highest level seen at each frequency, drawn as a line.
- **Noise Floor:** the typical background level, the 20th percentile of the Spectrum.
- **Signal Level:** the power inside the Passband, in dBFS.
- **SNR:** Signal Level compared to the noise in the Passband, in dB.
- **View:** which part of the Spectrum is shown (zoom and pan).
- **Colormap:** the colors the Waterfall uses for levels.
- **Squelch:** muting audio when the Signal Level is under a threshold.
- **Stereo:** WFM left and right channels, decoded when a Pilot is found.
- **Pilot:** the 19 kHz tone that marks a stereo WFM station.
- **De-emphasis:** the treble cut that undoes the station's treble boost (75 µs in the Americas, 50 µs elsewhere).
- **RDS:** Radio Data System, the digital text sent alongside WFM.
- **PI:** the station's RDS code number.
- **PS:** the 8-character station name sent by RDS.
- **RT:** RadioText, the 64-character message sent by RDS.
- **PTY:** Program Type (Rock, News…).
- **Bookmark:** a saved frequency with name, Mode, Bandwidth and group.
- **Scanner:** steps through a Scan List looking for activity.
- **Scan List:** the channels the Scanner visits: Bookmarks or a Range.
- **Settle:** wait after tuning before listening.
- **Dwell:** how long the Scanner listens on a channel.
- **Hold:** staying on a channel while its Squelch is open.
- **Hang:** extra Hold time after the signal goes away.
- **Lockout:** removing a channel from the current scan.
- **IQ Recording:** saving the raw samples.
- **Audio Recording:** saving the demodulated sound.
- **Snapshot:** the latest results the DSP thread shares with the UI.
- **Action:** a request from the UI that needs the shell (Start, Record, Bookmark changes, Scanner steps…).
- **DSP Chain:** the steps from Sample Block to sound, meters and RDS.
- **Halted:** streaming stopped because logs can't be cleaned.
- **Status Bar:** the strip at the bottom with Device Status, Sample Rate, Dropped Samples and audio state.
