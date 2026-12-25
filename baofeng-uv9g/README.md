# UV-9G Programmer

Read, edit and write the programming of a Baofeng UV-9G radio on Linux. What it does and why: [spec.md](spec.md).

New to radios? Open the Learn tab (or press F1) for a step-by-step tutorial, and the GMRS Rules tab for the law with links.

Not yet tried on a real radio. It backs the radio up before every write; keep those backups.

## Start (one step)

```sh
./start.scm            # pulls the latest main, builds with Guix, starts the app
./start.scm --demo     # same, with the built-in Demo radio
```

Saves, CSV exports and diagnostics go to `exports/` in this folder (ignored by git) when started with `start.scm`.

It uses the checkout it sits in, or clones the repo to `~/src/radio_repo` (or `$RADIO_REPO_DIR`). If the Guix build fails it starts from the sources instead.

## Run by hand

From this folder, on Guix:

```sh
guix shell python python:tk -- env PYTHONPATH=src python3 -m uv9g          # with the cable
guix shell python python:tk -- env PYTHONPATH=src python3 -m uv9g --demo   # no radio needed
```

To open serial ports your user must be in the `dialout` group (add it to `supplementary-groups` in your system config).

## Install

```sh
guix package -f guix.scm      # gives `uv9g-programmer` and a launcher entry
```

## Test

```sh
guix shell -D -f guix.scm -- env PYTHONPATH=src python3 -m pytest
guix shell -D -f guix.scm python-mypy -- python3 -m mypy --strict src/uv9g tests
```

The UI smoke test runs only when `DISPLAY` is set.
