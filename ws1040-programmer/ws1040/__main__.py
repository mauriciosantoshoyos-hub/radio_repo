"""Run the app: python -m ws1040 [file]."""

from __future__ import annotations

import sys


def run() -> int:
    """Start the window and return its exit status."""
    from ws1040.ui.app import main

    return main(sys.argv)


if __name__ == "__main__":
    raise SystemExit(run())
