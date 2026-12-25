# Total Spectrum Tutorial: spec

Version 1.0, 2026-12-25. Status: Beta.

## Purpose

A hands-on course on radio frequency, for one learner who is a beginner and
wants to reach expert topics: the physics of radio waves, how radio carries
information, amplification, antennas and why their length matters,
propagation, and the whole spectrum from AM broadcast through Bluetooth,
Wi-Fi 6 and Wi-Fi 7. Wherever it fits, a lesson has experiments the learner
can do with their own Baofeng UV-9G (GMRS handheld), Whistler WS1040
(scanner) and an RTL-SDR dongle. The learner holds a GMRS licence and no
amateur licence, and lives near Port St. Lucie, Florida.

It is a Go + Svelte web app in the go-app shape (PipeTrack's core),
AppManager-compatible, installable as a PWA, and started on Guix by
`start.scm`.

## Glossary

One vocabulary for this spec, the code and the screens. Radio terms the
learner meets are in the in-app glossary (`web/src/lib/glossary.js`), which
the Glossary page shows.

| Term | Meaning |
|---|---|
| **Course** | Every Unit and Lesson, in order (`web/src/lib/course.js`). |
| **Unit** | A group of Lessons at one Level, such as "Foundations". |
| **Level** | Beginner, Intermediate or Expert. Units are ordered by Level. |
| **Lesson** | One topic page: its Body, Experiments, Quiz and Sources. Identified by a Slug. |
| **Body** | A Lesson's text and Demos, a Svelte component in `web/src/lib/lessons/`. |
| **Demo** | An interactive widget inside a Body (`web/src/lib/demos/`), driven by pure maths in `rf.js`. |
| **Experiment** | Hands-on steps for one Device, with Safety lines and a Notebook entry. |
| **Device** | WS1040, UV-9G, RTL-SDR or Computer: what an Experiment uses. |
| **Transmitting experiment** | An Experiment that keys the UV-9G on GMRS. All others are receive only. |
| **Safety line** | A legal or safety reminder shown with an Experiment (`rules` in `experiments.js`). |
| **Quiz** | A Lesson's multiple-choice questions, each with the right answer and why. |
| **Attempt** | One checked Quiz, or a "Mark as read" click (an Attempt with no questions). |
| **Progress** | What is saved per Lesson: Completed, Best score and Total. |
| **Completed** | A Lesson whose Quiz was passed (3 of 4 or better) or that was marked read. |
| **Notebook** | The learner's saved notes, one entry per Experiment. |
| **Slug** | An id: lowercase words of letters and digits joined by single hyphens, 1–40 characters. |
| **Spectrum Lab** | The live spectrum and waterfall view of a Source. |
| **Source** | Where Spectrum Lab samples come from: the Demo band or an RTL-SDR through rtl_tcp. |
| **Demo band** | A simulated band of typical signals, labelled "Simulated", so the Lab works without hardware. |
| **Sampler** | The one running loop on the server that reads a Source and makes Frames. |
| **Frame** | One spectrum line: 512 levels in tenths of dBFS, lowest frequency first. |
| **Tuning** | Source, centre frequency, sample rate and gain sent to start the Sampler. |
| **Key-up** | The demo's "Simulate my key-up on GMRS 1" signal, shown for 4 seconds. |
| **Display** | The Light/Dark choice and text size, kept per browser. |

## Course

Five Units, twenty Lessons:

1. **Foundations** (Beginner): What a radio wave is; The spectrum map; Decibels, watts and dBm; Who may transmit where, and staying safe.
2. **Getting a signal across** (Beginner): AM and FM; Antennas, and why length matters; How far signals go.
3. **Radios in practice** (Intermediate): Simplex, repeaters and tones; Inside a receiver; Amplifiers and transmitters; Digital modulation; Trunked radio and talkgroups; Your three receivers compared.
4. **The wireless world** (Intermediate): Wi-Fi from 802.11b to Wi-Fi 7; Bluetooth and BLE; Phones, GPS and satellites.
5. **Expert modules** (Expert): Signals in time and frequency (Fourier); I/Q and software-defined radio; OFDM, OFDMA and MIMO; Noise, sensitivity and link budgets.

Rules:

1. Every Lesson has a Body, at least one Source (an https link), and a Quiz of 3 to 50 questions; every question's answer is one of its choices and has a "why".
2. Lessons list their Experiments by id; every Experiment belongs to at least one Lesson.
3. Facts that change or that the law sets (Wi-Fi 7 features, GMRS rules, FCC and Florida rules) cite their source in the Lesson's Sources.
4. Units run Beginner, then Intermediate, then Expert (a test checks).
5. The course map shows each Lesson's Completed tick and best score, overall progress, and a link to the first Lesson not yet Completed.

## Demos

Each Demo is a Svelte component whose maths lives in pure, tested functions
(`rf.js`, `plot.js`, `bands.js`, `sdr.js`). Demos: wave and wavelength;
spectrum map with the three Devices' coverage; decibel calculator; GMRS
channel explorer; AM/FM in time and frequency; antenna lengths to scale;
radio horizon and free-space loss; repeater and tone simulator; superhet
image finder; amplifier clipping and harmonics; QAM constellation with
noise; trunking step-through; Wi-Fi generations, 2.4 GHz overlap and
channels per band; Bluetooth channels and hopping; ISS Doppler; Fourier
square wave; I/Q phasor; Shannon capacity with MIMO; full link budget;
Spectrum Lab.

## Experiments

1. Every Experiment is legal for a GMRS licensee without an amateur licence. Receive-only unless it transmits on GMRS within 47 CFR Part 95 Subpart E.
2. A Transmitting experiment always shows the call-sign rule (95.1751), "listen first, keep it short", and, when a receiver is near, the low-power, keep-a-few-metres-away line (a test checks the call-sign line).
3. Nothing jams, decrypts, or uses encrypted traffic. Repeaters only with the owner's permission. Florida s. 843.16 is shown where police or fire frequencies are scanned.
4. An RTL-SDR Experiment opens a Spectrum Lab at its preset.
5. The Notebook box saves on "Save to notebook". Saving empty text deletes the entry.

## Progress

`GET /api/progress` lists the signed-in user's rows. `PUT /api/progress/{slug}`
takes `{score, total, completed}`:

1. The Slug must be valid (else 404). `0 ≤ score ≤ total ≤ 50` (else 400). Unknown fields are refused.
2. Saving merges with what is stored (`MergeProgress`): Completed never goes back to false; the best score is kept as a share of its questions, replaced when the new Attempt is a better share or the old score no longer fits a smaller quiz; an Attempt with no questions keeps the old score.
3. Read and write happen in one transaction.
4. A Quiz checks the answers, shows each "why", and saves; passing (at least 3 of 4) sends `completed: true`. "Mark as read" sends `{0, 0, true}`.
5. `DELETE /api/progress` forgets every row of the user; Notebook entries stay. The page asks first.

## Lab notebook

`GET /api/notes` lists the user's entries, newest first. `PUT /api/notes/{slug}`
takes `{text}`: trimmed, at most 20,000 characters (else 400); empty text
deletes the entry. The Notebook page lists every entry with its Lesson.

## Spectrum Lab

1. One Sampler at a time, shared by the server. `POST /api/sdr/start` takes a Tuning (`source` demo or rtl, `center_hz` 24–1766 MHz, `rate_hz` one of 1.024, 1.4, 1.8, 2.048, 2.4 MS/s, `gain_tenths` −1 for automatic or 0–500). Retuning the same Source keeps the connection; another Source replaces the Sampler.
2. The rtl_tcp address comes only from the environment (`SDR_ADDR`, default `127.0.0.1:1234`), never from a request.
3. **rtl_tcp:** read the 12-byte header (`RTL0`, tuner type, gain-step count; anything else is refused as "not rtl_tcp"); send sample rate, frequency, gain mode and gain as 5-byte commands (command byte + big-endian uint32); read unsigned 8-bit I/Q pairs continuously.
4. Every 100 ms the Sampler takes 4096 samples, applies a 1024-point Hann window and FFT to each block, averages their power (dBFS), keeps the strongest of each pair of bins (512), smooths with the previous Frame (α 0.5) and publishes it.
5. `GET /api/sdr/frame?after=N` answers with the newest Frame when its sequence number is above N, and with the status alone otherwise. The page polls every 100 ms and draws the spectrum line and a scrolling waterfall.
6. The Sampler stops itself when nobody has asked for a Frame for 30 s, when rtl_tcp can't be reached, refuses, or stops sending; the status then carries a plain sentence saying why. `POST /api/sdr/stop` stops it.
7. The Demo band (`DemoStations`) simulates FM broadcast, aircraft AM, the ISS downlink, NOAA weather, GMRS users and a repeater, a P25 control channel and ADS-B bursts, plus the Key-up (`POST /api/sdr/keyup`, 4 s).
8. The page shows the pointer's frequency, the strongest signal (ignoring the centre bins' DC spike) and its height above the noise floor (the median), and marks known services in view.

## Display

The Display page offers Light, Dark or "Follow my system", and A−/A+ text
size in 1 px steps (12–28 px) with Reset. Both are kept in localStorage
(`tst.theme`, `tst.font`) and applied by a small script in `app.html` before
the page draws.

## Accounts and deployment

The go-app core: username or email plus password, admin-invited users, a
password reset by email, an admin Users page. Runs in rootless podman from
the Containerfile; `/healthz` answers the four AppManager keys.
`appmanager.json` follows the AppManager contract. AppManager expects it at
the repository root, so deploying this app from inside `packet_wrangler`
needs AppManager to support an app folder, or the folder moved to its own
repository.

## Start script

`start.scm` (Guile) finds or clones the packet_wrangler checkout, pulls the
latest `main` (a failed pull is not fatal), and execs
`guix shell -m manifest.scm -- ./run-local.sh` in this folder.
`run-local.sh` reinstalls web packages when the lock file changed, builds
the UI and the Go server, makes a first admin password once in
`$XDG_CONFIG_HOME/total-spectrum-tutorial/admin-password` (mode 600), starts
`rtl_tcp` on 127.0.0.1:1234 when `rtl_test -t` finds a dongle, and serves on
http://localhost:8087 with data in `$XDG_DATA_HOME/total-spectrum-tutorial`.
It stops rtl_tcp when the server stops. There is no `guix.scm` package: a
Guix package would need every npm dependency packaged, so the manifest
gives a reproducible build environment instead.

## Tests

- Go: the pure rules (Slugs, Attempts, `MergeProgress` with an all-inputs invariant check, notes), access rules for every route, users see only their own rows, the FFT against a plain DFT, tone placement and level, rtl_tcp header and commands, the demo band (weather radio and Key-up visible), the Sampler against a fake rtl_tcp server, and the "no dongle" error.
- Web (`npm test`): radio maths, plotting, bands and GMRS plan, Spectrum Lab helpers, Display, and the course's structure (ids, quizzes, sources, experiments, safety lines, glossary).
- `npm run check:render` renders every Lesson Body, Quiz and Experiment once to catch errors without a browser.
- Not tested: a real RTL-SDR, a real Guix build of `start.scm`, and the pages in a real browser.
