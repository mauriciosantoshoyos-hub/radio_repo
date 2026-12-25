# Aerial: spec review log

## v1.0 (2026-12-25)

- **What changed:** first version of the spec, written with the code.
- **Why:** M asked for a clear, complete desktop interface for an RTL-SDR Dongle, with every radio feature visible, and left every decision to Claude.
- **Decided:** everything in "Decided here (you can overrule)". Points settled while building:
  - Meters divide summed bins by the window's noise bandwidth, so a carrier reads its real power.
  - The Waterfall clears on a hardware retune, so old lines never show wrong frequencies.
  - `--sim` picks the Simulated Device for one run only.
  - Halt also stops recordings and the Scanner; the desktop notification is parked.
  - Turbo is exempt from the Colormap brightness test.

## v1.0, same day: start.scm

- **What changed:** added `start.scm` and a line in Scope about it.
- **Why:** M's standing rule: every Guix program gets a start.scm that pulls the repo, builds and starts the app.
- **Decided:** same shape as the UV-9G and WS1040 start.scm files; falls back to a CMake build in a guix shell.
