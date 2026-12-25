"""Start the app: ``python -m uv9g [--demo] [--debug] [IMAGE]``.

This is the outer shell. It reads the environment, sets up logging and
Preferences, makes the Tk window and hands over to `uv9g.ui.app.App`.
See spec: Architecture.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    """Read the command line.

    Args:
        argv: Arguments after the program name.
    """
    parser = argparse.ArgumentParser(prog="uv9g-programmer",
                                     description="Program the Baofeng UV-9G handheld radio.")
    parser.add_argument("image", nargs="?", help="a radio image (.img) to open")
    parser.add_argument("--demo", action="store_true", help="start with the Demo radio chosen")
    parser.add_argument("--debug", action="store_true", help="log at debug level")
    return parser.parse_args(list(argv))


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the app until its window closes.

    Args:
        argv: Command-line arguments; None reads ``sys.argv``.

    Returns:
        The exit status.
    """
    args = parse_args(sys.argv[1:] if argv is None else argv)
    import tkinter as tk

    from .logs import log_event, setup_logging
    from .storage import app_paths, checkout_app_dir, load_prefs
    from .ui import dialogs
    from .ui.app import App
    from .ui.theme import apply_scaling, read_xft_dpi, screen_dpi

    paths = app_paths(os.environ, Path.home(), checkout_app_dir())
    holder: list[App] = []
    logger, handler = setup_logging(paths.state, args.debug,
                                    lambda halted: holder[0].on_halt(halted) if holder else None)
    log_event(logger, logging.INFO, "app.start", "App started", demo=args.demo)
    prefs, note = load_prefs(paths, datetime.now())
    if note:
        log_event(logger, logging.WARNING, "prefs.rejected", "Preferences rejected", reason=note)
    try:
        root = tk.Tk(className="uv9g-programmer")
    except tk.TclError as exc:
        log_event(logger, logging.ERROR, "app.stop", "No display", reason=str(exc))
        print(f"uv9g-programmer: can't open a window ({exc}).", file=sys.stderr)
        return 1
    scale = apply_scaling(root, screen_dpi(read_xft_dpi(), root.winfo_fpixels("1i")))

    def report(exc: type[BaseException], value: BaseException, tb: object) -> None:
        logger.error("Unexpected error", exc_info=(exc, value, tb),  # type: ignore[arg-type]  # Tk passes a traceback
                     extra={"ev": "app.exception", "fields": {"type": exc.__name__}})
        dialogs.show_message(root, "Something went wrong",
                             f"The app hit an unexpected error ({exc.__name__}). It keeps running; "
                             "your work is still here.", "Help ▸ Save diagnostics makes a file for a bug report.")

    root.report_callback_exception = report
    app = App(root, paths, prefs, logger, handler, scale, args.demo)
    holder.append(app)
    if args.image:
        app.open_path(args.image)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
