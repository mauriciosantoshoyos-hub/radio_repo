# WS1040 Programmer

Read, edit and write a Whistler WS1040 scanner's programming on Linux. What it does and why: [docs/spec.md](docs/spec.md).

![Overview](docs/images/overview-light.png)

New to scanners? Open the **Learn** page (or press F1) for a guided tour of radio basics, every button on the WS1040, and practice exercises.

Not yet tried on a real scanner. Every write saves a backup first, in `~/.local/share/ws1040-programmer/backups/`.

## Start (Guix, one step)

```sh
./ws1040-programmer/start.scm            # or: guile start.scm, from anywhere
```

Exports and saves go to `exports/` in this folder (ignored by git) when started with `start.scm`.

It pulls the latest main (or clones radio_repo into `~/src/radio_repo`, or `$RADIO_REPO_DIR`), builds the app with Guix and starts it. Pass a memory file to open it: `./start.scm my-scanner.img`.

## St. Lucie County channel lists

Ready-to-import CSV files for Port St. Lucie and St. Lucie County, and how to import them: [channel-lists/st-lucie/](channel-lists/st-lucie/).

## Run (Guix, by hand)

```sh
guix shell -f ws1040-programmer/guix.scm -- ws1040-programmer
```

Or from this folder, without packaging: `guix shell python python-pyside-6 -- python3 -m ws1040`.

To open the cable without root, your user needs the `dialout` group (Guix: add it to `supplementary-groups` in your system configuration and reconfigure).

## Build

```sh
guix build -f ws1040-programmer/guix.scm
```

## Test

```sh
guix shell -D -f ws1040-programmer/guix.scm python-mypy -- sh -c 'cd ws1040-programmer && python3 -m pytest && mypy'
```
