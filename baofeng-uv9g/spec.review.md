# UV-9G Programmer: spec change log

## v1.0 (2026-12-25)

- First version, written with the code.
- Protocol and Memory Map taken from CHIRP's `baofeng_wp970i.py` (class UV9G) and `baofeng_common.py`.
- Decided: Tkinter and the standard library only; full read and Backup before every Write; write only changed blocks; Merged Write keeps the radio's own bytes; Verify on by default; CHIRP `.img` files; built-in Demo Radio. All listed under "Decided here".
