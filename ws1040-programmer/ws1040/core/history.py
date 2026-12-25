"""Undo and redo over immutable images (see spec: Editing model)."""

from __future__ import annotations

from dataclasses import dataclass

LIMIT = 200


@dataclass(frozen=True, slots=True)
class History:
    """Every image the person can step back or forward to.

    Attributes:
        past: Older images, oldest first.
        present: The image being edited.
        future: Images undone, the next redo first.
        saved: The image last saved or read, to tell whether there are unsaved edits.
    """

    past: tuple[bytes, ...]
    present: bytes
    future: tuple[bytes, ...]
    saved: bytes


def start(image: bytes) -> History:
    """Return a fresh history for an image just opened or read.

    Args:
        image: The image.
    """
    return History((), image, (), image)


def push(h: History, image: bytes) -> History:
    """Return a history with a new edit on top (clears redo).

    Args:
        h: The current history.
        image: The image after the edit; an unchanged image adds nothing.
    """
    if image == h.present:
        return h
    return History((h.past + (h.present,))[-LIMIT:], image, (), h.saved)


def undo(h: History) -> History:
    """Return a history one step back (unchanged when there is nothing to undo).

    Args:
        h: The current history.
    """
    if not h.past:
        return h
    return History(h.past[:-1], h.past[-1], (h.present,) + h.future, h.saved)


def redo(h: History) -> History:
    """Return a history one step forward (unchanged when there is nothing to redo).

    Args:
        h: The current history.
    """
    if not h.future:
        return h
    return History(h.past + (h.present,), h.future[0], h.future[1:], h.saved)


def mark_saved(h: History) -> History:
    """Return a history whose present image counts as saved.

    Args:
        h: The current history.
    """
    return History(h.past, h.present, h.future, h.present)


def dirty(h: History) -> bool:
    """Return True when the present image has unsaved edits.

    Args:
        h: The current history.
    """
    return h.present != h.saved
