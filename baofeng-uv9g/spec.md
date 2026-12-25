# UV-9G Programmer: Spec v1.2

## 1. Goal

A Linux desktop app that Reads the programming of a Baofeng UV-9G handheld radio over its USB cable, lets the user edit Channels and Settings in a clear window, and Writes the result back. It saves Image Files that CHIRP can also open, and it makes a Backup of the radio every time before it writes.

## 2. Principle

**The radio is never put at risk.** When a choice trades convenience against the radio's safety, safety wins: back up first, write only what changed, keep the radio's own calibration, check after writing.

## 3. Scope

- **Platform:** Linux on X11 (the user runs Guix System with i3). Python 3.10 or newer with Tk. No other dependencies.
- **Radio:** Baofeng UV-9G (GMRS model, 128 Channels). Cable: the "328 Moto jack" screw-on programming cable that comes with the radio, which shows up as a USB serial port (`/dev/ttyUSB*`).
- **Out of scope:** other radios, the factory "service" settings (squelch calibration tables), firmware updates, Bluetooth, Windows and macOS.
- **License:** GPL-3.0-or-later. The Memory Map and Clone Protocol come from CHIRP (GPL-2.0-or-later), and the test image is CHIRP's.
- **Not tested on a real radio.** Everything was tested against CHIRP's recorded UV-9G image and the Fake Radio. See 5.13.

## 4. Architecture

One program, `uv9g-programmer` (Python package `uv9g`). Functional core, thin shell (coding-style skill).

| Module | Core or shell | Owns |
|---|---|---|
| `result` | core | `Err(kind, detail)`: errors as values |
| `codec` | core | BCD, digit and bit-field byte helpers |
| `layout` | core | Memory Map addresses and write ranges |
| `tones` | core | CTCSS and DCS lists, the tone field codec |
| `channel` | core | `Channel`, decode/encode of the 128 slots, frequency parsing |
| `settings` | core | the Settings table (`SPECS`) and read/write of each setting |
| `image` | core | `Image`, CHIRP `.img` Image Files, the blank Image |
| `merge` | core | Owned Bits and the Merged Write |
| `protocol` | core with I/O through a passed-in Port | Clone Protocol: Read, Write, Verify |
| `fake_radio` | shell (stands in for a device) | Fake Radio for tests and Demo Mode |
| `serialport` | shell | termios serial port, port list |
| `document`, `edits` | core | Document, Undo, move/insert/delete/sort, paste and template plans |
| `csvio` | core | CHIRP-style CSV import/export |
| `validate` | core | Checks |
| `bandplan` | core | GMRS/NOAA frequencies, Channel Templates |
| `tutorial` | core | Lessons and Glossary for the Learn tab (plain data) |
| `rules` | core | GMRS Rules pages, each rule with its source, and the law links |
| `hardware` | core | the radio's parts, keys, display icons and menu, from the UV-9G manual |
| `storage` | core + marked shell functions | XDG paths, timestamped names, Preferences, Backups |
| `logs` | core + shell handler | logging skill: JSON lines, rotation, caps, halt |
| `ui/*` | shell | Tk window: `app`, `channels`, `settings_tab`, `backups_tab`, `lesson_view` (Learn and GMRS Rules tabs, Radio Diagram), `dialogs`, `theme`; pure conversions in `ui/fields` |
| `__main__` | shell | start-up, logging, Preferences, Tk root |

Radio jobs run on a worker thread. The worker gets a `Job` (port, progress callback, cancel check, sleep) and posts results to a queue that the Tk loop polls every 40 ms. Nothing else is shared between threads.

Skills followed: coding-style, logging, guix.

## 5. Features

### 5.1 Clone Protocol

Source: CHIRP `chirp/drivers/baofeng_common.py` (download/upload) and `chirp/drivers/baofeng_wp970i.py` (class `UV9G`, magic `MSTRING_UV9G`), fetched 2026-12-25.

- Serial: 9600 baud, 8N1, raw, 1.5 s read timeout.
- **Enter Clone Mode:** send Magic `50 BB FF 20 12 05 25`; expect `06`; send `02`; expect 8-byte ident starting `AA`, ending `DD`; send `06`; expect `06`.
- **Read block:** send `53 addrHi addrLo size`; from the second read on, expect one `06` first; expect `58 addrHi addrLo size` + data; send `06`; pause 50 ms.
- **Write block:** send `58 addrHi addrLo 10` + 16 bytes; pause 50 ms; expect `06`.
- **Dropped Byte:** some radios drop the byte at `0x1FCF` in 64-byte reads. Detected when byte 15 of the `0x1FC0` block is `FF` (CHIRP's test). Then `0x1FC0–0x1FFF` is read again in 16-byte blocks.
- Errors: `no_response` (nothing answers), `bad_reply` (wrong answer), `refused` (no `06`), `cancelled`.

### 5.2 Read

1. Unsaved Changes → ask Save / Don't save / Cancel.
2. Cable Steps dialog (unless turned off; never for the Demo Radio).
3. Progress window: Enter Clone Mode, read the Aux Area (`0x1E80–0x1FFF`, as CHIRP's upload does), then `0x0000–0x1E7F` in 64-byte blocks. Cancel stops between blocks.
4. On success: save a Backup `…-uv9g-read.img`, replace the Document (Origin: radio), show the Channels tab.
5. If the Backup can't be saved (full disk): the Image still opens; the status bar says the backup failed.
6. On failure: a dialog with what happened and Advice (5.12). Nothing changes.

### 5.3 Write

1. Pending editor edits are applied first.
2. Confirmation: port, where the Image came from, how many Channels and Settings changed since the Baseline (first 6 channels and 4 settings listed), and a "Check the radio after writing" box (remembered).
3. Cable Steps (as Read).
4. The job: Enter Clone Mode → read the whole radio (as Read) → save Backup `…-uv9g-before-write.img`. **If the Backup can't be saved, stop; nothing is written.**
5. Work out the target (Merged Write, 5.4), compare with what the radio holds, and write only the 16-byte blocks that differ, inside CHIRP's full write ranges (`0x0000–0x0DEF`, `0x0E00–0x17FF`, `0x1E80–0x1FFF`).
6. Verify (if ticked): read the written blocks back (64-byte reads below `0x1FC0`, 16-byte reads from there) and compare.
7. Done dialog: blocks written, checked or not, the Backup's name, "turn the radio off and on". The Baseline becomes the written Image.
8. Nothing differs → "Nothing needed writing"; no writes.
9. Errors after writing started (`write_failed`, `cancelled_partial`, `verify_failed`) name the Backup and say to use Restore to radio. "Stop writing" asks to cancel between blocks.

### 5.4 Merged Write

The app only owns the bits it knows (Owned Bits): the 128 channel records and name records (whole), and the exact bits of every row in the Settings table (read-only text excluded). Every other bit comes from what the radio holds right now. So a new Image, or one from another radio, can never overwrite this radio's squelch calibration or unknown bytes.

### 5.5 Restore to radio (Exact Write)

From the Backups tab. Writes every byte of a Backup (same ranges and changed-blocks rule). Refused with `aux_mismatch` when the Backup's Aux Area (`0x1F00–0x1F5F`, `0x1F70–0x1F7F`, `0x1F90–0x1FBF`, CHIRP's comparison) differs from the radio, because that means it came from another radio.

### 5.6 Channels

- **Channel Table:** columns Ch, Name, RX MHz, Duplex, Offset/TX, TX tone, RX tone, Power, Width, Scan, BCL, Service, Checks. Empty slots greyed; rows with warnings amber, errors red; zebra rows. Search filters by number, name, frequency or service. "Show empty slots" toggles (remembered).
- **Channel Editor** (right panel): Name (≤7, radio's character set), RX MHz, Duplex (Simplex, + Offset, − Offset, Split, TX off), Offset or TX MHz, TX tone and RX tone (None / CTCSS list / DCS list + Inverted), "Copy TX tone to RX", Power (High 5 W, Mid 1 W, Low 0.5 W), Bandwidth (Wide/Narrow), Scan, Busy lockout, PTT ID, S-Code. Errors show live under the form and disable Apply. Apply (or Enter) stores; Revert; Clear slot. An empty slot pre-fills from the channel above it (or GMRS 1).
- **Many selected:** the editor says so; the right-click menu sets Power, Bandwidth, Scan, Busy lockout or TX off for all, and offers copy, paste, insert, delete, clear, move, sort, templates.
- **Toolbar:** Insert slot (refused when slot 127 is in use), Delete (closes the gap), Clear, Move up/down (Ctrl+↑/↓), Sort by frequency (the selection, or all), GMRS / weather….
- **Hard limits** (refused): RX/TX outside 130–180 or 400–521 MHz, not a 10 Hz step, name too long or bad character, DCS code the radio lacks, CTCSS outside 60–300 Hz.
- An unreadable slot (bad BCD or tone) shows as "unreadable", is kept byte for byte, and is replaced only when the user saves a channel there.

### 5.7 Channel Templates

"Add GMRS and weather channels" (toolbar, Edit menu, right-click): GMRS 1–22 (8–14 narrow and Low), repeaters 15R–22R (+5 MHz), NOAA WX1–WX7 (TX off, not scanned), from a chosen start slot (default 1). Asks before replacing used slots; reports channels that didn't fit past 127.

### 5.8 Checks

Never block a Write. Shown in the table's Checks column, the editor, and View ▸ Show all checks.

- Error: unreadable slot.
- Warning: RX or TX outside the radio's own Band Limits; GMRS 8–14 not narrow and Low; non-standard CTCSS tone.
- Warning: transmits outside GMRS; a GMRS license doesn't allow it (47 CFR 95.1761, 95.1763).

### 5.9 Settings

Settings Groups on the left, the group's form on the right, all drawn from `SPECS`. Changing a field applies at once (combobox pick, checkbox, Enter or leaving the field) and is undoable; a bad value shows why and reverts. Groups: Audio and squelch, Display and lights, Scanning and dual watch, Power and timers, Keys and menus, Alarm, Repeater tail, VFO A, VFO B, Memory mode, FM radio, DTMF (15 signal codes, ANI, timing), Messages (power-on lines editable; factory and firmware lines read-only), Band limits. Offsets: see `settings.py`, each row from CHIRP's `MEM_FORMAT`. The FM station keeps whichever of CHIRP's three storage methods the radio uses; an unknown method is shown as unavailable.

### 5.10 Files

- **Image Files** (`.img`): memory (8192) + ident (8) + CHIRP metadata (`\x00\xffchirp\xeeimg\x00\x01` + base64 JSON with vendor Baofeng, model UV-9G). Open accepts that, plain 8192-byte dumps, and 8200-byte files. Refused: too short, wrong size, damaged metadata, another model (named in the message).
- **Save** writes atomically (temp file + rename). Save as suggests `<timestamp>-uv9g.img`.
- **CSV:** CHIRP's columns. Export all channels (`<timestamp>-uv9g-channels.csv` suggested). Import puts rows at their Location; asks before replacing; skipped rows listed with line numbers. BCL, PTT ID and S-Code aren't in CSV; on import they're kept from the slot.
- **Clipboard:** Copy puts CSV on the system clipboard; Paste reads it (from this app, CHIRP or a spreadsheet), keeping gaps, first row at the selected slot.
- **New** starts from the Blank Image: no channels, factory settings from the recorded radio.

### 5.11 Editing and Undo

Every change is a new Image; up to 200 Undo steps (Ctrl+Z / Ctrl+Y, Edit menu shows the step's name). Unsaved Changes show as a dot in the title and "unsaved changes" under the app name. Quit, New, Open, Read and Open backup ask Save / Don't save / Cancel.

### 5.12 Errors and Advice

Each Err kind maps to one Advice line (`ui/fields.py`). Examples: `permission_denied` → add "dialout" to supplementary-groups on Guix, reconfigure, log out and in; `port_busy` → close CHIRP; `no_response` → check power, the screw-on plug, volume, port, then power-cycle. Unexpected exceptions are logged, shown once, and the app keeps running.

### 5.13 Demo Mode

The port list always has "Demo radio (no cable)", a Fake Radio holding CHIRP's recorded UV-9G image. Read and Write work against it (slowed so progress shows), and writes persist until the app closes. `--demo` starts with it chosen. It answers like a real radio as CHIRP's code expects; it is not proof that a real radio behaves the same.

### 5.14 Look and Feel

- **View Buttons** in the header, under the radio controls, always on screen and one click each: Text size A−, the current size ("11 pt"), A+, Reset; Theme ☀ Light and ☾ Dark, the chosen one highlighted. The same choices stay in the View menu.
- Light and Dark themes (explicit choice), remembered.
- A−, A+, Reset and Ctrl+−, Ctrl++, Ctrl+0: 1 pt steps, 7–28 pt, reset to 11 pt, remembered. Table columns and row heights follow the font.
- DPI-aware: Tk scaling from `Xft.dpi` (X resources) when set, else Tk's own measure.
- Window size and place remembered.

### 5.15 Backups

Every Read and every Write saves a Backup in `$XDG_DATA_HOME/uv9g-programmer/backups/`. Never deleted by the app (8 KB each). Backups tab: newest first, Open in editor, Restore to radio…, Refresh, Open folder.

### 5.16 Running (start.scm)

`start.scm` (a Guile script, run as `./start.scm [--demo] [IMAGE]`) does everything in one step:

1. **Find the Checkout:** the radio_repo checkout it sits in; otherwise `$RADIO_REPO_DIR`, else `~/src/radio_repo`.
2. **Clone or pull:** clone the repo there if it's missing; otherwise `git pull --ff-only origin main`. A failed pull (offline, local commits) is reported and the copy already there is used. Uses `guix shell git` when git isn't installed.
3. **Build:** `guix build -f baofeng-uv9g/guix.scm`. Guix reuses the last build when nothing changed.
4. **Start:** set `UV9G_EXPORT_DIR` to `<checkout>/baofeng-uv9g/exports`, then run the built `uv9g-programmer`, passing on the arguments.
5. **Build failed:** start from the sources with `guix shell python python:tk` instead, so the app still opens.
6. **No Guix on PATH, or the clone fails:** a one-line error and exit status 1.

### 5.17 Learn tab

A step-by-step tutorial for someone new to radio, opened from the Learn tab, Help ▸ Tutorial or F1. Help ▸ How channels work (overview) opens the overview lesson.

- **First launch:** a dialog offers to open it ("Open the tutorial" / "Not now"); shown once (`tutorial_offered`).
- **Layout:** Lessons listed by section on the left; the page on the right; Back, "n of N", Next at the bottom.
- **Sections and Lessons:** Start here (Welcome, How channels work (overview): channels and their columns, the GMRS channel groups with their power and bandwidth limits and sources, weather channels, simplex and repeaters with a Repeater Diagram, tones, shared repeater pairs, scanning, the A/B lines and dual watch); Your UV-9G (The radio at a glance, Keys and knobs, The display, Everyday use, Changing a setting by hand, Charging and care); Radio basics (Frequencies and channels, Simplex and repeaters, Tones, Power and bandwidth); GMRS (GMRS and your license, The GMRS channels, Finding and adding a repeater, NOAA weather radio); Using this app (Read, Edit a channel, Add the GMRS and weather channels, Write, Backups); Look it up (Glossary).
- **Radio Diagram:** a drawing of the top, front, left and right sides with the manual's parts 1–19 numbered; clicking a part highlights it and says what it does. Drawn positions are a guide; the manual doesn't say which side the accessory jack is on (drawn on the right).
- **Tables:** keys (press and hold), display icons and the radio's menu 0–41, all from the UV-9G manual.
- **Try buttons** jump to the matching place: Channels, Settings, Backups, GMRS Rules, the Channel Template, the Demo Radio, Read.
- **Repeater Diagram:** your radio sends on 467.6750 (the input), the repeater repeats on 462.6750 (the output) to other radios; not clickable.
- Text follows the text size and the theme.

### 5.18 GMRS Rules tab

A plain summary of the law for using the UV-9G under a GMRS license. Every rule names its source. Opens with "This is not legal advice… the official text wins" and the date it was checked (2026-12-25).

- **Pages:** Read this first; Your license (47 U.S.C. 301; 95.1705: 18+, ten-year term, immediate family, emergency use, sharing; 95.1743 minors); Saying your call sign (95.1751); Channels, power and bandwidth (95.1763, 95.1767, 95.1773); What you may do (95.1731); What you may not do (95.1733, 18 U.S.C. 1464, 47 U.S.C. 333); Using repeaters; Your radio's FCC approval (95.1761 and what was found for the UV-9G); State law (Florida: 316.304 headsets, 843.16 receivers on police/fire frequencies in vehicles with who is exempt, 316.305 texting); The law and official pages (links).
- **UV-9G approval finding:** a retailer lists FCC ID 2AJGM-P52UV (Part 95E); the FCC grant for that ID names model P52UV, not UV-9G. The page says so and tells the user to check the label under the battery.
- **843.16:** amateur license holders are exempt by name; a general proviso covers "any radio station licensed by the Federal Communications System"; GMRS isn't named, and the page says that plainly.
- **Links** open in the browser (`webbrowser`); with no browser the address is copied to the clipboard.

### 5.19 First launch, missing pieces

- No Preferences file → defaults (Dark, 11 pt, verify on, cable steps on).
- Broken Preferences → kept as `<timestamp>-prefs.json.bak`, defaults used, logged.
- No cable → status says so; the Demo Radio is chosen.
- **Cable pulled out during a Read or Write** → the transfer stops, a message says "The cable was unplugged…" (with advice to write again if it was a write, and where the Backup is), and the window stays usable. The port turns errors that mean the device vanished (EIO, ENXIO, ENODEV, EBADF, or readable-but-empty) into `CableUnplugged`; closing the port afterwards is safe.
- No display → message on stderr, exit 1.

## 6. Settings and saved files

| File | Location | Format |
|---|---|---|
| Preferences | `$XDG_CONFIG_HOME/uv9g-programmer/prefs.json` | JSON: `theme` (light/dark), `font_pt` (7–28), `port` (device path or `demo`), `verify_after_write`, `show_connect_steps`, `show_empty`, `last_dir` (Open's folder), `export_dir` (folder last saved or exported to), `geometry`, `tutorial_offered` |
| Backups | `$XDG_DATA_HOME/uv9g-programmer/backups/<timestamp>-uv9g-read.img`, `…-uv9g-before-write.img` | Image File |
| Log | `$XDG_STATE_HOME/uv9g-programmer/uv9g-programmer.log` | JSON lines |
| Rotated logs | same folder, `<timestamp>-uv9g-programmer.log` | JSON lines |
| Exports folder | `$UV9G_EXPORT_DIR` (start.scm sets `<checkout>/baofeng-uv9g/exports/`); else `exports/` in this folder when run from a checkout; else `$XDG_DATA_HOME/uv9g-programmer/exports/`. Made on first use; ignored by git (`.gitignore`). | where Save as, Export CSV and Save diagnostics start, until the user saves somewhere else (`export_dir`) |
| Saved images and CSV | user picks, starting in the exports folder; `<timestamp>-uv9g.img`, `<timestamp>-uv9g-channels.csv` | Image File, CSV |
| Diagnostics | user picks, starting in the exports folder; `<timestamp>-uv9g-programmer-diagnostics.zip` | logs + versions, no Preferences or images |

Timestamps: `YYYY-MM-DDTHHMMSS`, local time; a clash in the same second adds `-2`, `-3`. Backups stay in the data folder, not the exports folder, so cleaning the checkout can never remove them.

## 7. Logging

Follows the logging skill: one JSON object per line (`t`, `lvl`, `src`=`uv9g-programmer`, `ev`, `msg`, flat extras), info by default, `--debug` for debug. Limits: 5 MB file, 10 days, 20 backups, 50 MB folder; cleanup at start, after rotation, hourly. This program owns its folder.

Sizing: normal use is about 20 lines a session; heavy debug use about 50 lines per radio job, at most a few thousand a day (under 1 MB/day). 50 MB is far over double that for 10 days.

Events:

| ev | lvl | when |
|---|---|---|
| `app.start` | info | start (`demo` flag) |
| `app.stop` | info / error | quit (`reason`), or no display |
| `app.exception` | error | uncaught exception (main thread or radio job) |
| `prefs.rejected` | warn | broken Preferences replaced |
| `prefs.save_failed` | warn | Preferences couldn't be saved |
| `radio.read_failed` | warn | Read failed (`reason` = Err kind) |
| `radio.write_failed` | warn | Write failed (`reason`) |
| `radio.read_done` | debug | Read worked (`dropped_byte`) |
| `radio.write_done` | debug | Write worked (`blocks`, `verified`) |
| `backup.save_failed` | warn | Backup after a Read failed |
| `file.open_failed` | warn | Image, CSV or Backup couldn't be opened |
| `file.save_failed` | warn | Save, export or diagnostics failed |
| `logs.resumed` | info | logs have room again after a halt |

Privacy: never logs channel names, frequencies, messages, DTMF codes or file contents.

Halt: if cleanup can't get the folder under its cap, a red bar says "Logs are full. Please troubleshoot." with the folder, Open folder and Retry; Read and Write are disabled; one desktop notification (`notify-send` if present); retry every 60 s.

## 8. Tests

`pytest` (73 tests) and `mypy --strict` (Python 3.11 target), both clean.

- **Codecs and tones:** BCD both ways, bad BCD, every DCS code both polarities, labels.
- **Channels:** decode CHIRP's recorded image (GMRS1 at 462.5625 MHz, 67.0 Hz; GMRS8 narrow, Mid, D023N); every recorded slot re-encodes the same; empty slot clears both records; TX off; Duplex derivation; hard-limit refusals; property test: any valid Channel in any slot round-trips (300 examples).
- **Settings:** recorded values (squelch, timeout, LEDs, VFO A/B, shift, FM 103.5, band limits, power-on line, MR channels); every setting round-trips; a bit-field write touches only its bits; refusals; FM storage methods kept.
- **Image Files:** round trip, plain dump, too short, wrong size, wrong model.
- **Clone Protocol (Fake Radio):** Read with and without Dropped Byte, under both readings of the leading `06`; silent radio; Write changes only edited blocks and verifies; Merged Write keeps calibration and unknown bytes; Exact Write refuses another radio and restores a Backup; Backup failure writes nothing; refused write reports partial; corrupted write fails Verify; cancel during the read writes nothing; nothing to write; block helpers; second session.
- **Real serial path:** termios `SerialPort` reads the Fake Radio over a pty; open errors; port listing; the cable pulled out mid-Read and while idle.
- **Cable pulled out (needs X):** Read and Write in the real window cut off part way show the unplugged message and leave the window usable.
- **Editing:** Undo/Redo, move/insert/delete/sort, changed slots and settings, paste plans (gaps, overflow), templates, CSV round trip and cross tones, bad CSV rows, Checks, merge mask, editor form round trip and errors, setting text round trip, table cells and search, bulk changes, Advice, Backup names, icon.
- **Storage and logs:** XDG paths, timestamped names with `-2`, Preferences parse/clean/font steps, broken Preferences kept aside, Backups saved and listed, cleanup limits, log line format, rotation name.
- **Learn and GMRS Rules:** unique lesson keys; every Try action and drawing is known; every rule names a source; links are https; disclaimer present; UI labels the tutorial names exist; glossary sorted; navigation bounds; parts 1–19 inside their views and found by click; menu 0–41; the first-launch offer is remembered; the overview lesson is second and cites 95.1763, 95.1767 and 95.1773; Repeater Diagram arrows join boxes that don't overlap.
- **UI smoke (needs X):** real window, Read on the Demo Radio, edit a channel, Write, two Backups, Undo, font and theme, the View Buttons (A+, Reset, Light, Dark), every Learn and GMRS Rules page, a click on the Radio Diagram, Help's overview lesson, Try buttons, Quit; the typed channel name is not in the log.

- **start.scm:** run with real Guile against a stand-in `guix`: inside a checkout (pull), alone (clone), second run (pull), build failure (falls back to sources), no Guix (error).

Not tested: a real UV-9G and cable; a real Guix build or `guix shell` (no Guix here); log soak test; the fcc.gov links (the FCC site refuses automated checks; the other links were opened on 2026-12-25).

## 9. Milestones

- **M1 (this version):** everything above.
- **M2:** first run on a real radio; fix whatever the radio disagrees with; record a real Read as a test image.

## 10. Parked

- Squelch calibration ("service") tables.
- VFO tones and offsets beyond CHIRP's list; the radio's global BCL byte.
- Repeater directory import (RepeaterBook).
- AppImage.

## 11. Decided here (you can overrule)

- **Python + Tkinter, standard library only** (termios for serial, no pyserial), so it runs from a plain `guix shell python python:tk`.
- **Separate read before every write, in the same session,** to make the Backup. CHIRP itself reads only the Aux Area before writing; the extra reads use the same command.
- **Write only changed 16-byte blocks** inside CHIRP's full ranges, instead of the whole range.
- **Merged Write by default;** Exact Write only for Restore from Backups.
- **Verify after writing on by default.**
- **CHIRP `.img` as the file format,** so CHIRP and this app share files.
- **Channel numbers 0–127,** as CHIRP and the radio's memory number them.
- **Checks never block a Write;** only hard limits are refused.
- **"Keypad locked" uses the keylock byte** (CHIRP's UI reads the side B channel byte for it, which looks like a CHIRP bug).
- **Dark theme and 11 pt by default.**
- **Text size and theme are header buttons** (View Buttons), one click each, because M asked not to open a menu for them. The small status-bar buttons were removed.
- **Demo Radio built in** so the app can be tried with no cable.
- **GPL-3.0-or-later** for this folder.
- **Learn and GMRS Rules are tabs in the main window** (they follow the font size and theme with no extra code), not a separate window.
- **Transmitting outside GMRS is now a Check warning** (it was a note), because a GMRS license doesn't allow it.
- **start.scm defaults to `~/src/radio_repo`** when it isn't inside a checkout, and falls back to running from the sources when the Guix build fails.

## 12. Open questions

None right now. Unverified facts (need a real radio): the exact Settings meanings CHIRP marks only by name (for example "Broadcast FM radio", "Keypad locked"); whether a real UV-9G accepts reads after writes in one session (Verify); whether it needs a power cycle between sessions.

## 13. Glossary

- **Aux Area:** radio memory `0x1E80–0x1FFF`: messages, calibration, band limits.
- **Backup:** an Image File of the whole radio saved automatically before it is changed.
- **Band Limits:** the radio's own VHF/UHF edges, stored at `0x1FC0`.
- **Baseline:** the Image as last read from the radio or opened; Write compares against it.
- **BCL (Busy Lockout):** the channel won't transmit while it hears a signal.
- **Blank Image:** a new Image with no channels and factory settings.
- **Cable Steps:** the "turn off, connect, turn on" dialog before a Read or Write.
- **Channel:** one programmed memory: frequencies, name, tones, power and flags.
- **Channel Editor:** the form beside the Channel Table.
- **Channel Table:** the list of the 128 slots.
- **Channel Template:** ready-made GMRS, repeater and NOAA channels.
- **Checks:** advice about channels; never blocks a Write.
- **Checkout:** the local git copy of radio_repo that start.scm updates and builds.
- **Clone Mode:** the radio's programming mode, entered with the Magic.
- **Clone Protocol:** the byte-level conversation over the cable.
- **Demo Radio / Demo Mode:** the built-in Fake Radio in the port list.
- **Document:** the Image being edited, with its file, Baseline and Undo history.
- **Dropped Byte:** a radio quirk that loses byte `0x1FCF` in 64-byte reads.
- **Duplex:** how TX relates to RX: Simplex, + Offset, − Offset, Split, TX off.
- **GMRS Rules tab:** the summary of the law for GMRS licensees, with sources and links.
- **Exact Write:** writing every byte of a Backup (Restore to radio).
- **Fake Radio:** an in-memory radio that speaks the Clone Protocol.
- **Learn tab:** the built-in tutorial.
- **Lesson:** one page of the Learn or GMRS Rules tab.
- **Image:** the radio's 8192 bytes of memory plus its 8-byte ident.
- **Image File:** an Image saved in CHIRP's `.img` layout.
- **Magic:** the 7 bytes that put the UV-9G in Clone Mode.
- **Memory Map:** where each value lives in the 8192 bytes.
- **Merged Write:** writing Owned Bits from the Image and everything else from the radio.
- **Owned Bits:** the bits this app knows how to edit.
- **Port:** a USB serial device, or the Demo Radio.
- **Preferences:** theme, font size and other choices remembered between launches.
- **Radio Diagram:** the clickable drawing of the UV-9G's parts in the Learn tab.
- **Repeater Diagram:** the drawing in the overview lesson of how a repeater passes a signal on.
- **Read:** copying the whole radio into the app.
- **Settings:** radio-wide options (squelch, lights, VFOs, DTMF, messages…).
- **Settings Group:** one page of Settings.
- **Slot:** one of the 128 memory positions, 0–127; empty, a Channel, or unreadable.
- **Unsaved Changes:** differences between the Document and the last save, read or open.
- **Verify:** reading written blocks back and comparing.
- **Exports Folder:** the ignored `exports/` folder where saves and exports start.
- **View Buttons:** the always-visible text size and theme buttons in the header.
- **Write:** putting the Image into the radio.
