# UV-9G Programmer

Read, edit and write the programming of a Baofeng UV-9G radio on Linux. What it does and why: [spec.md](spec.md).

Not yet tried on a real radio. It backs the radio up before every write; keep those backups.

## Run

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
