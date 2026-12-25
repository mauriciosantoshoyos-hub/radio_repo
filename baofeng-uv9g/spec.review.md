# UV-9G Programmer: spec change log

## v1.2 (2026-12-25)

- Added 5.17 Learn tab (beginner tutorial, Radio Diagram, keys, icons, menu, glossary, first-launch offer, F1) and 5.18 GMRS Rules tab (plain summary of 47 CFR Part 95E, US Code, Florida statutes, with sources and links). Asked for by M on a call.
- Florida 843.16 spelled out: amateur licensees exempt by name; the FCC-station proviso; GMRS not named.
- UV-9G FCC approval: retailer gives FCC ID 2AJGM-P52UV; the FCC grant names model P52UV, not UV-9G. Stated as found.
- Checks: transmitting outside GMRS raised from note to warning.
- New Preference `tutorial_offered`.

## v1.1 (2026-12-25)

- Added 5.16 Running (start.scm): one step that clones or pulls packet_wrangler, builds with Guix and starts the app; falls back to running from sources if the build fails. Asked for by M.
- Added Checkout to the Glossary; start.scm tests and its defaults noted under Tests and Decided here.
- guix.scm leaves cache folders out of the source so they don't force rebuilds.

## v1.0 (2026-12-25)

- First version, written with the code.
- Protocol and Memory Map taken from CHIRP's `baofeng_wp970i.py` (class UV9G) and `baofeng_common.py`.
- Decided: Tkinter and the standard library only; full read and Backup before every Write; write only changed blocks; Merged Write keeps the radio's own bytes; Verify on by default; CHIRP `.img` files; built-in Demo Radio. All listed under "Decided here".
