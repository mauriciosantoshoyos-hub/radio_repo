# WS1040 Programmer: Spec v1.3

## 1. Goal

A Linux desktop app that reads the whole programming of a Whistler WS1040 handheld scanner over its USB cable, lets you edit every setting in a clear window, and writes it back safely. It also opens and saves files from the common Windows editor (PSREdit500), mirrors the scanner's screen and keys, and manages its V-Scanner Folders.

## 2. Principle

**Never lose the scanner's programming.** Every Write first reads the scanner and saves a Backup, then writes, then reads back and compares. Bytes the app does not understand are kept exactly as they were read.

## 3. Scope

- **Platform:** Linux on X11 (written for Guix System with i3). Any Linux with Python 3.10+ and PySide6 works.
- **Scanner:** Whistler WS1040. The same memory layout is used by the WS1065, GRE PSR-500/600 and RadioShack PRO-106/197/651/652, so the app works with them too; nothing here is model-specific except the factory default welcome text and signal bars.
- **Cable:** the WS1040 USB programming cable, or any 3.3 V USB serial adapter wired as a crossover to a 3.5 mm stereo plug (tip = scanner TX, ring = scanner RX, sleeve = ground).
- **Out of scope:** the RadioReference database download, firmware updates, the scanner's Clone mode (radio to radio), Windows and macOS builds, and the Tune command (its mode byte values are not published).
- **License:** the app's code has no license file yet (the repo owner chooses). PySide6/Qt are LGPL and are used as separate shared libraries.
- **Not verified on hardware:** this app was built and tested against the documented formats and a simulated scanner. It has not been tried on a real WS1040.

### Sources

Everything about the wire protocol and memory layout comes from these public sources. Nothing was taken from vendor software.

- OpenPSR protocol notes: `docs/radios/psr500/protocol.md` and memory map `docs/radios/psr500/memory-map.md` in github.com/kgasso/openpsr (GPL-3.0). Those notes are themselves from GRE's published RCIP appendix, wire captures and single-change diffs. They report hardware validation on PSR-500/600 and PRO-106/197/651/652; the WS1040 is listed there as "supported, not validated". This app re-implements the documented facts in its own code; no OpenPSR code or test vectors were copied.
- Whistler WS1040 owner's manual (rigpix.com copy): object types, limits (1,800 objects, 20 Scan Lists, 21 V-Scanner Folders, 250 Search Lockouts), menu settings and ranges.

### What could not be checked

- Whether a WS1040 answers exactly like the PRO-652 the notes were made on. The vendor editor uses one layout for all ten models, which is good evidence but not proof.
- The handheld's exact key set over Send Key. The app shows the published key codes in a handheld-like layout.
- The OpenPSR memory map text says the CTCSS list has 52 entries; its own table has 51 (Search plus 50 tones). This app uses Search plus the 50 standard tones, which matches the two spot values in the map (index 13 = 100.0 Hz, 24 = 146.2 Hz).

## 4. Architecture

One program, `ws1040-programmer`, written in Python with PySide6.

| Part | Files | Job |
|---|---|---|
| Core (pure) | `ws1040/core/*.py` | Memory Image codec, Checksum, Fields, Objects, CSV, files, Undo history, remote and V-Scanner byte formats. No I/O. |
| Shell | `ws1040/shell/serialport.py`, `transfer.py`, `logs.py` | Serial port (termios, no extra library), Read, Write and Safe Write, Remote Control polling, V-Scanner commands, logging. |
| Window | `ws1040/ui/*.py` | Pages, Field Forms, themes, worker threads. |
| Learn content | `ws1040/learn/*.py` | Lessons, glossary, the hardware table (pure data). |
| Start script | `start.scm` | Clone or pull the repo, build with Guix, start the app (5.15). |

- The code follows the **coding-style** skill (functional core, thin shell, immutable `bytes` images, errors as `Err` values, `mypy --strict`), the **logging** skill and the **pyside-app** skill. Install and packaging follow the **guix** skill.
- Every edit makes a new Image. The window keeps one History of Images (undo and redo).
- Scanner work runs on a `QThread` (`Job`); the window never blocks.

## 5. Features

### 5.1 Connection

- The toolbar's Port picker lists `/dev/ttyUSB*` and `/dev/ttyACM*`, named from `/dev/serial/by-id`. The ↻ button looks again. The last Port is remembered.
- The port is opened only for one Job and closed after. Settings: 115200 baud, 8N1, no flow control, DTR and RTS raised, exclusive open.
- **Test** asks for Status (`02 41 03 44`) and reports whether the scanner answered. It never changes anything.
- **Cable unplugged:** pulling the cable out while a port is open (a Read, Write, Test, V-Scanner job, the keypad copy or the Live Panel) stops that work and says "The cable was unplugged…"; the window stays open and usable. The port turns read and write errors that mean the device vanished (EIO, ENXIO, ENODEV, EBADF, or readable-but-empty) into `CableUnplugged`. Worker threads never let an error escape, and the crash handler only opens a window on the GUI thread (a window opened from a worker thread crashed Qt).
- Errors: no permission (says to join the `dialout` group, on Guix through `supplementary-groups`), port busy, port missing, no answer (says to check the scanner is on its normal screen, not Clone, and the cable is a crossover).

### 5.2 Read from scanner

1. Send `02 43 00 03 46` (C 00), wait 110 ms, send `02 50 01 03 54` (P 01), wait 110 ms, send raw `45` (E).
2. The scanner sends 511 Blocks back to back (about 7.6 s). Each Block is `55 55`, 128 data bytes, then a check word big-endian, `0xFFFF - sum(data)`.
3. Bytes before the first `55 55` are skipped. Reading stops after 67,452 bytes or 3 s of silence.
4. Every Block's check is verified, the Image is 65,408 bytes and must start `01 05`.
- Errors: nothing arrived (`no_data`: wait 10 s after a transfer and try again), short stream, bad check (loose cable). The open Image is not replaced on error.
- Unsaved edits: asks before replacing them.

### 5.3 Write to scanner (Safe Write)

1. Ask for confirmation, naming the Port and the Backup folder. When the Image did not come from a scanner or file, warn that it replaces everything on the scanner.
2. Refuse if the Image is not 65,408 bytes, lacks `01 05`, or its Checksum is wrong.
3. **Backup:** Read the scanner (5.2). If that fails, stop: nothing is written. Save it as `<timestamp>-ws1040-backup.img` (written to a `.part` file, then renamed).
4. Wait 8 s (the scanner needs time between transfers).
5. Send C 00, wait 110 ms, send P 03 (`02 50 03 03 56`). Wait up to 2.5 s for `E`; if it does not come, stop with "nothing was written".
6. Send the 511 Blocks, one every 50 ms (the scanner writes flash between Blocks).
7. Wait 8 s, Read again and compare byte for byte. Hit Counts are left out of the compare because the scanner updates them by itself.
8. Report: "Written and checked" with the Backup path, or the number of differing bytes and the first offset, with the advice to write the Backup back.

### 5.4 Files

- **Open** accepts a plain Image (65,408 bytes, `.img`), a PSREdit500 file (the raw Block stream, 67,452 bytes, `.bin`) and a saved V-Scanner Folder (64,781 bytes). The size decides.
- **Save** keeps the format the file was opened in, under its own name; **Save as** suggests a timestamp-first name (`<timestamp>-ws1040.img`, or the open file's name with a fresh stamp in place of any old one) and picks the format by extension (`.bin` = PSREdit500 layout, anything else `.img`). Saves are atomic (`QSaveFile`).
- **New memory** builds a factory default Image from the documented defaults (welcome "Whistler / WS1040 / Whistler Group", signal bars 190-320, empty Object Table, valid Checksum).
- A file path on the command line opens that file.

### 5.5 Editing model

- An Image is immutable. A Field says where one setting lives (offset, kind, mask, range). One generic codec reads and writes every Field, so every form in the window is built from a tuple of Fields.
- Every accepted edit refreshes the General Configuration Checksum (`0x06FB`, LE16, so the sum of `0x0000..0x06FA` plus the Checksum is 5) and is pushed on the History (200 steps). Ctrl+Z and Ctrl+Shift+Z / Ctrl+Y step through it.
- A refused value (out of range, too long, not plain ASCII, off the 625 Hz step) shows a red sentence above the form for 6 s, and the form goes back to the stored value.
- Bytes outside known Fields are never touched. Bits outside a Field's mask are kept.

### 5.6 Overview page

- The welcome text drawn on a scanner-style screen, counts of Channels, Systems, Talkgroups, Searches, Scan Lists on and Search Lockouts, a memory bar (slots used of 1,852), and Checks (broken chains, Talkgroups pointing at a missing System, Channels without a frequency, Systems with no Talkgroups, wrong Checksum).
- Quick buttons: Read, Write, Open, New.

### 5.7 Channels page

- Table: object number, name, frequency, mode, tone/code, Scan Lists, priority, lockout, Hit Count. A filter box matches any column.
- Detail: tone or code picker (follows the squelch type: CTCSS list, DCS list, P25 NAC typed as 3 hex digits), Scan List picker (1-20, Favorites, Skywarn), then every Channel Field.
- Add (lowest free slot, editor's default record: AUTO mode with SuperTrack, delay 2.0 s, list 1), Duplicate (Hit Count zeroed), Delete (slot freed and zeroed; several rows at once).
- CSV import and export (5.12).

### 5.8 Trunking page

- Systems list with talkgroup counts. **+ System** offers the 7 System Types. A Motorola or P25 System takes 10 slots from the top of memory; EDACS and LTR take 4.
- Tabs: **System** (type and the Fields that apply to it, as the vendor editor grays the rest), **Frequencies** (32 LCNs), **Custom tables** (16 rows; Motorola 800/900, VHF/UHF and P25 manual only), **Talkgroups**.
- Changing type across families (Motorola/P25 ↔ EDACS/LTR) keeps the head slot, frees the rest and takes new slots from the lowest free ones; the record is cut to 128 bytes or zero-filled to 320. EDACS/LTR get roam thresholds 0; Motorola/P25 get 95/75 when they were 0; P25 auto, EDACS and LTR drop custom tables.
- Changing the fleet map preset resets the 8 custom blocks; changing a service type switches all its groups on (vendor editor behavior).
- Talkgroups: ID shown and typed as decimal, hex or native (EDACS AFS `AA-FFS`, LTR `A-HH-UUU`), Wildcard switch, group or private, all alert and scan settings. Add, Add Wildcard, Duplicate, Delete, CSV import (skips IDs already in the System) and export.
- Deleting a System asks first and also deletes its Talkgroups (undo is possible).

### 5.9 Searches page

- Limit Search (from/to, mode AM/FM/Auto), Service Search (7 service types with their group or channel checkboxes), Spectrum Sweeper (all bands or public safety, each band group, special 1 MHz sweep). Each takes 2 slots.
- A Limit Search keeps its second copy of the low frequency (+0x21) in step.

### 5.10 Scan lists, Settings, Weather, Lockouts, Advanced pages

- **Scan lists:** 20 names (16 characters), on/off, member counts, default Scan List.
- **Settings:** LED color presets (color picker), welcome text, display, sound, battery, scanning and priority, signal bars, desktop-only (WS1065) settings, Quick Text.
- **Weather:** weather priority, check interval, alarm times, 1050 Hz detect, per-channel attenuation, 10 SAME entries (location 6 digits with `*` for any; event `***` or one of the 53 NWS codes; alert; locked out).
- **Lockouts:** add by MHz, remove selected; kept sorted, at most 250.
- **Advanced:** every timer and threshold from the map, with the default in each tooltip.

### 5.11 Remote keypad page (one-to-one)

- **Connect** opens the Port and polls Status and Screen about 10 times a second. It shows the 4 × 16 screen with F, T, G, A, S icons and signal bars, the mode, frequency, signal, battery or external power, and the LED's color.
- The keypad sends Send Key (`02 4B <code> 03 sum`) with at least 200 ms between keys. Keys act like the scanner's own, so some change its programming.
- After 10 polls with no answer it says the scanner stopped answering. Reading, writing or V-Scanner work disconnects it first.
- Kept as an exact copy of the scanner on purpose: it is where the guide's step-by-step lessons are practiced. Connecting it disconnects the Live Panel, and the other way round (one port, one user).

### 5.12 CSV

- Channels: `Name, Frequency, Mode, Squelch, Tone/code, Scan lists, Priority, Lockout, Delay, Delay time, Attenuator, AudioBoost, Alarm, LED color`. Talkgroups: `Name, ID, Type, Scan lists, Priority, Lockout, Delay, Delay time, AudioBoost, Alarm, LED color`.
- **Export names:** the save dialog suggests a timestamp-first name in the exports folder (or the folder last saved to), so one click saves: `<timestamp>-ws1040-channels.csv`, and `<timestamp>-ws1040-talkgroups-<system>.csv` (system name in lower case, letters, digits and dashes). The name can still be changed.
- Import needs a header row. Only Name and Frequency (or Name and ID) are required. Blank cells keep defaults. Bad rows are skipped and listed by row number; good rows are added.

### 5.13 V-Scanner page

- **List folders** reads each Folder's 26-byte header (name, empty, header check).
- **Open in editor**, **Save to file** (timestamp-first name), **Store current memory here** (asks for a name and confirmation), **Erase** (asks; cannot be undone).
- Protocol: C 00, then `Z 01` and ENQ (`05`) answered by ACK (`06`), retried every 1.2 s up to 12 times; read `R <letter> <addr BE> <len BE>`, write `W <letter> <len BE>` then one data frame, erase `E <letter>`; leave with `Z 00`. Letter is `'0' + folder`.
- Folder content: header (writer byte `11`, `FF`, name, part lengths `06FB 0E78 E780`, sum of the first 24 bytes) then Image `0x0002..0x06FC`, `0x0980..0x17F7`, `0x1800..0xFF7F`. Rebuilt Images get `01 05` and zeros in the gaps, as the vendor editor does.
- Writing a Folder never changes main memory.

### 5.14 Look and feel

- Light and Dark themes chosen explicitly with toolbar buttons or the View menu; the choice is remembered.
- **A−**, **A**, **A+** change the text size in 1 pt steps (7-24 pt, default 10, reset with **A**); remembered. Ctrl+-, Ctrl+=, Ctrl+0.
- DPI-aware: Qt 6 high-DPI scaling with pass-through rounding, so 125% and 150% stay sharp.
- Window size, position and the last page are remembered.

### 5.15 Start script

- `start.scm` (a Guile script, runnable as `./start.scm` or `guile start.scm`) does everything in one step:
  1. Finds the radio_repo checkout: `$RADIO_REPO_DIR`, else the checkout the script sits in, else `~/src/radio_repo`.
  2. Clones the repo when it is missing; otherwise pulls the latest `main` with `--ff-only`. A failed pull (offline, local edits) prints a line and goes on with the files already there. A failed clone stops with a reason.
  3. Builds with `guix build -f ws1040-programmer/guix.scm` (Guix rebuilds only when the code changed). A failed build stops; the build's own messages say why.
  4. Sets `WS1040_EXPORT_DIR` to `<checkout>/ws1040-programmer/exports`, then starts the built program, passing its arguments on (so `./start.scm my.img` opens that file).
- git comes from the profile, or from `guix shell git` when it is not installed. Without Guix the script stops and says so.

### 5.16 First launch

- Opens on the Overview with a New memory (nothing written anywhere). The port picker shows what it finds, or `/dev/ttyUSB0`.
- The Overview shows a "New to scanners?" card with **Open the guide** and **Not now**. Either choice hides it for good (`learn_offered`); the guide stays one click away on the Learn page and in Help.

### 5.18 Live Panel (no menu digging)

- A second live page for a connected scanner. It polls Status and Screen like the Remote keypad and shows: frequency (large), the name of the programmed Channel on that frequency (from the memory open in the app), mode, a signal meter (raw reading scaled 180-420 to 0-100%, a guess documented in code), receiving / digital / tone matched, battery or external power, the LED's color and the screen's text in one line.
- One-click Actions, each a short sequence of the scanner's own keys (`ws1040/core/panel.py`), sent 200 ms apart and 300 ms after FUNC: Scan, Hold/resume (PSE), Manual, Back to last hit (FUNC TUNE), Scan Favorites, Weather, Skywarn (FUNC WX), Search, Spectrum Sweeper (FUNC SCAN), Lock out temporary (L/OUT) and permanent (FUNC L/OUT), Make priority, Add to Favorites (FUNC FAV), Attenuator, Priority checking (FUNC PRI), Global attenuator (FUNC ATT), Backlight, Key lock (FUNC Light).
- Scan list switches 1-20 (digit, 0 for 10, FUNC + last digit for 11-20); they work while scanning.
- Go to a frequency: typed or double-clicked from the open memory's Channels; sends TUNE, the digits with the decimal point, ENT. It uses the mode Tune last used. Frequencies are checked like any stored one (step, range, cellular).
- Shown as not possible over the cable: volume and squelch (knobs), jumping straight to a Talkgroup (no command for it), changing a search range or any setting (edit, then Write), holding a key.
- The remote protocol has only Status, Screen, Send Key and Tune (Tune is not used: its mode byte is unpublished), so every Action is key emulation; none has been tried on a real scanner.

### 5.17 Learn (built-in guide)

- A **Learn** page, Help → "Learn: guide and tutorials" (F1), "Tour of the scanner's buttons" and "Key quick reference".
- 43 Lessons in 7 groups: Start here, Radio basics, Your WS1040 (hardware), On the scanner step by step, Using this app, Practice (7 exercises, one comparing the Remote keypad with the Live Panel), Reference (laws and references, key card, glossary). Plain words, written for someone new to radio.
- Lessons link to app pages (`app:<page>`) and to each other (`lesson:<key>`). Web links open in the browser.
- **Hardware drawing:** a simplified front view of the WS1040 drawn from a data table (`ws1040/learn/hardware.py`). Clicking a knob, key or jack explains it, with its FUNC job. Positions are approximate and say so; names and functions come from the WS1040 manual. Where the manual is silent (the backlight key's printed label, how to turn off) the text says so.
- **Progress:** Mark as done puts a check by the lesson; remembered in `learn_done`. The last lesson open is remembered in `learn_current`.
- **Save as HTML** saves the open lesson (the key card prints well) with a timestamp-first name.
- Lesson text follows the Light/Dark theme and the A−/A+ text size.
- **Laws and references:** plain summaries, with official links (Florida Senate, govinfo.gov), of Florida Statutes 843.16 (scanners in vehicles and businesses; exemptions; a GMRS license is not an amateur license, so by the text it does not exempt), 18 U.S.C. 2511 and 2510 (what may be listened to; encrypted is not "readily accessible"), 47 U.S.C. 605 (sharing or using what you hear) and 47 U.S.C. 302a / 47 CFR 15.121 (cellular blocking). Marked "not legal advice". Linked from Welcome and Digital radio.
- Facts kept to the WS1040's real abilities: P25 Phase I yes; P25 Phase II, DMR, NXDN and encryption no.

## 6. Settings and saved files

| What | Where | Format |
|---|---|---|
| Settings | `$XDG_CONFIG_HOME/ws1040-programmer/ws1040-programmer.ini` | Qt INI: `theme` (`light`/`dark`), `font_pt`, `port`, `last_dir` (Open's folder), `export_dir` (folder last saved to), `page`, `geometry`, `learn_offered`, `learn_done`, `learn_current` |
| Backups | `$XDG_DATA_HOME/ws1040-programmer/backups/<timestamp>-ws1040-backup.img` | plain 65,408-byte Image |
| Logs | `$XDG_STATE_HOME/ws1040-programmer/ws1040-programmer.log` | JSON lines |
| Exports folder | `$WS1040_EXPORT_DIR` (start.scm sets `<checkout>/ws1040-programmer/exports/`); else `exports/` in this folder when run from a checkout; else `$XDG_DATA_HOME/ws1040-programmer/exports/`. Made on first use; ignored by git (`.gitignore`). | where every save and export dialog starts, until the user saves somewhere else (remembered as `export_dir`) |
| Exports and saves | the user picks, starting in the exports folder; suggested `<timestamp>-ws1040-channels.csv`, `<timestamp>-ws1040-talkgroups-<system>.csv`, `<timestamp>-ws1040.img`, `<timestamp>-ws1040-<lesson>.html`, `<timestamp>-ws1040-vscanner-NN.img` | CSV, Image or PSREdit500 `.bin`, HTML |
| Theme arrows | `$XDG_CACHE_HOME/ws1040-programmer/arrows-<theme>/` | two small SVGs |

Timestamps are local time, `YYYY-MM-DDTHHMMSS`; a clash in the same second adds `-2`, `-3` after the stamp. Backups are never deleted by the app, and stay in the data folder rather than the exports folder, so cleaning the checkout can never remove them.

## 7. Logging

- Follows the logging skill: one JSON object per line (`t`, `lvl`, `src`, `ev`, `msg`), level info, files 0600 in a 0700 folder.
- Events: `app.start`, `app.stop`, `app.crash`, `port.open`, `port.open_failed`, `port.closed`, `read.done`, `read.failed`, `write.done`, `write.failed`, `write.backup`, `vscanner.done`, `vscanner.failed`, `file.open`, `file.open_failed`, `file.save`, `file.save_failed`, `logs.rotated`, `logs.cleanup`, `logs.cleanup_failed`.
- Never logged: memory contents, names or text typed, keys pressed, file contents.
- Rotation at 5 MB to `<timestamp>-ws1040-programmer.log`; cleanup at start and after rotation: older than 10 days, more than 20 backups, folder over 50 MB. Expected volume is a few dozen lines a day (about 5 KB), so the caps are far from reach.
- The app is not a daemon, so a failed cleanup does not halt it: the failure is logged and the app goes on. Three failed log writes in a row trigger a cleanup.

## 8. Tests

`pytest` with a simulated scanner (`tests/fake_scanner.py`) built from the protocol notes, plus `mypy --strict`.

- **Wire:** documented command bytes, Block check, stream round trip (property test), leading noise, bad check, short stream, reply finding with bad frames.
- **Image and files:** Checksum rule on the default Image, size and signature errors, `.bin` round trip, timestamp names and clashes, a fresh stamp replacing an old one, safe name parts.
- **Cable unplugged:** the real port after its other end vanishes (read, write, closed twice); Read and Write jobs cut off part way; the keypad link's worker with unplug, other port errors and a bug; the keypad page frees the port and says why; the crash handler opens no window off the GUI thread.
- **Export names (window):** Channel and Talkgroup CSV exports suggest timestamp-first names in the exports folder (made on first use), save there, and then remember the folder last saved to. Exports folder choice: start.scm's variable, then the checkout, then the data folder.
- **Settings:** defaults read back, flags and bit groups keep neighbors, inverted flag, range and text errors, Lockouts packed ascending and capped, SAME alert bits (Siren 4 = `0x0A`), LED presets, frequency parsing (step, range, cellular block).
- **Objects:** new Channel bytes and slot, deleted slot reused and zeroed, Motorola 10-slot chain from the top, EDACS 4-slot chain, LCN straddling two slots, Talkgroup record and System delete, Duplicate zeroes hits, type change across families both ways, Searches and Sweepers, Scan List bits, Talkgroup ID formats round trip, Wildcard, squelch codes, Checks, Hit Counts left out of verify, Channel and Talkgroup CSV.
- **Start script:** run by hand with stand-ins for `guix` and the app: inside a checkout (pull, build, start with an argument) and from elsewhere (fresh clone, build, start). Not yet run with real Guix.
- **Transfers:** Read, silent scanner, Safe Write backs up then verifies, never writes without a Backup, reports a mismatch, refuses a bad Checksum, Remote Control status/screen/keys, V-Scanner list/store/read/erase without touching main memory.
- **Live Panel:** every Action uses real key codes and never ends on FUNC; documented shortcuts (Skywarn, permanent lockout, sweeper); scan list keys 1, 10, 13, 20 and out of range; tune keys for whole and fractional MHz and a blocked frequency; key sequence reaches the simulated scanner with the right gaps; channel lookup by frequency; signal scaling; window test lists channels and keeps buttons off until connected.
- **Learn:** laws lesson names each law and links only official sites; lesson keys unique; every link goes to a real page or lesson; pages match the navigation; required topics present; at least 5 exercises; every drawn key is a real remote key; parts inside the drawing and not overlapping; clicking a part's center finds it; the key card lists every part; progress round trip; window test opens a lesson, follows a link, marks done.
- **History and logs:** undo/redo/dirty, cleanup plan by age, count and folder size, JSON line format.

## 9. Milestones

- **1.0 (this):** everything above.
- **1.1:** try on a real WS1040 and record the results here; fix whatever differs.

## 10. Parked

- Import from RadioReference (needs an account and its API terms).
- ARC500 `.gr5` import.
- Tune command, once its mode byte values are known.
- Printing a channel list.

## 11. Open questions

None right now.

## Decided here (you can overrule)

- **"dialogs"** in the request was read as "download": the app downloads (reads) and uploads (writes).
- **PySide6** rather than Tkinter, for a polished look; the Tkinter font and theme rules were applied anyway.
- **Folder:** `ws1040-programmer/` in radio_repo, beside the other radio apps (moved from packet_wrangler on 2026-12-25).
- **No serial library:** termios directly, so the only dependency is PySide6.
- **Hit Counts are ignored** when verifying a write.
- **Cellular frequencies are refused** when typed (the scanner cannot receive them).
- **New Image defaults** use the WS1040 model's welcome text and signal bars.
- **Start script checkout:** `~/src/radio_repo` when the script runs outside a checkout and `$RADIO_REPO_DIR` is not set.
- **Theme colors:** teal accent; the screen is green-backlit in Light and amber in Dark.

## Glossary

- **Backup:** the scanner's memory read and saved just before a Write.
- **Block:** 128 bytes of memory framed as `55 55`, data, check word.
- **Channel:** a conventional frequency object (kind 0).
- **Chain:** the slots a multi-slot Object uses, linked through the Object Table.
- **Checksum:** the LE16 at `0x06FB` covering `0x0000..0x06FA`.
- **Exports Folder:** the ignored `exports/` folder where save and export dialogs start.
- **Field:** one setting's location and rules; the window's forms are built from Fields.
- **Folder:** one of the 21 V-Scanner saved memories.
- **Hit Count:** a counter the scanner keeps per object.
- **History:** the undo and redo list of Images.
- **Image:** the 65,408-byte memory, as read from the scanner.
- **Job:** one piece of scanner work on a worker thread.
- **Action:** one Live Panel button: a named key sequence.
- **Lesson:** one page of the built-in guide.
- **Live Panel:** the one-click control page for a connected scanner.
- **Remote keypad:** the one-to-one copy of the scanner's screen and keys.
- **LCN:** a trunking System's channel number with its frequency (32 per System).
- **Lockout (Search Lockout):** a frequency that Searches skip (up to 250).
- **Object:** anything programmed in the Object area: Channel, System, Talkgroup, Search, Sweeper.
- **Object Table:** the LE16 per slot at `0x0980` giving kind, head bit and next slot.
- **Port:** the serial device the cable shows up as.
- **Read:** downloading the Image from the scanner.
- **Remote Control:** talking to a connected scanner live: the Remote keypad and the Live Panel.
- **Safe Write:** Backup, Write, read back and compare.
- **Scan List:** one of 20 lists, plus Favorites (21) and Skywarn (22), that Objects belong to.
- **Search:** a Limit Search or Service Search object (kind 3, 2 slots).
- **Slot:** one 32-byte record at `0x1800 + 32·n`; there are 1,852.
- **Sweeper:** a Spectrum Sweeper object (kind 4, 2 slots).
- **System:** a trunking system object (kind 2): Motorola, P25, EDACS or LTR.
- **System Type:** one of the seven trunking types.
- **Talkgroup:** a trunked group or private ID object (kind 1) belonging to a System.
- **V-Scanner:** the scanner's 21 Folders of saved memory.
- **Wildcard:** a Talkgroup that matches every ID (`FF FF FF`).
- **Write:** uploading an Image into the scanner.
