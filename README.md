# radio_repo

Radio apps and notes.

- [ws1040-programmer/](ws1040-programmer/): read, edit and write a Whistler WS1040 scanner's programming. Includes St. Lucie County channel lists.
- [baofeng-uv9g/](baofeng-uv9g/): read, edit and write a Baofeng UV-9G radio, with GMRS lessons and rules.
- [sdr-app/](sdr-app/): Aerial, a desktop receiver for the RTL-SDR dongle (spectrum, waterfall, RDS, scanner).
- [total-spectrum-tutorial/](total-spectrum-tutorial/): web course on radio from basics to expert, with RTL-SDR experiments.

Each folder has a `start.scm` that pulls this repo, builds with Guix and starts the app, for example `./ws1040-programmer/start.scm`. The default checkout is `~/src/radio_repo` (or `$RADIO_REPO_DIR`).

These apps moved here from packet_wrangler on 2026-12-25 with their git history.
