# WS1040 Programmer

Read, edit and write a Whistler WS1040 scanner's programming on Linux. What it does and why: [docs/spec.md](docs/spec.md).

![Overview](docs/images/overview-light.png)

Not yet tried on a real scanner. Every write saves a backup first, in `~/.local/share/ws1040-programmer/backups/`.

## Run (Guix)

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
