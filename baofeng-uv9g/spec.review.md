# UV-9G Programmer: spec change log

## v1.1 (2026-12-25)

- Added 5.16 Running (start.scm): one step that clones or pulls packet_wrangler, builds with Guix and starts the app; falls back to running from sources if the build fails. Asked for by M.
- Added Checkout to the Glossary; start.scm tests and its defaults noted under Tests and Decided here.
- guix.scm leaves cache folders out of the source so they don't force rebuilds.

## v1.0 (2026-12-25)

- First version, written with the code.
- Protocol and Memory Map taken from CHIRP's `baofeng_wp970i.py` (class UV9G) and `baofeng_common.py`.
- Decided: Tkinter and the standard library only; full read and Backup before every Write; write only changed blocks; Merged Write keeps the radio's own bytes; Verify on by default; CHIRP `.img` files; built-in Demo Radio. All listed under "Decided here".
