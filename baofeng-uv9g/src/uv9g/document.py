"""The Document: the Image being edited, where it came from, and its history.

Every edit is a pure function from one Document to the next, which makes
Undo and Redo a matter of keeping old Images. See spec: Editing.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, replace
from typing import Callable, Optional, Sequence

from . import layout
from .channel import Channel, Slot, decode_channels, decode_slot, encode_slot
from .image import Image
from .result import Err, Result
from .settings import Spec, Value, read_setting, write_setting

UNDO_LIMIT = 200


class Origin(enum.Enum):
    """Where the Document's Image came from."""

    NEW = "new"
    FILE = "file"
    RADIO = "radio"


@dataclass(frozen=True, slots=True)
class Step:
    """One entry in the Undo history.

    Attributes:
        image: The Image before the edit.
        label: What the edit did, such as ``Delete 3 channels``.
    """

    image: Image
    label: str


@dataclass(frozen=True, slots=True)
class Document:
    """The state of the editor.

    Attributes:
        image: The Image being edited.
        saved: The Image as last saved, read or opened; Unsaved Changes
            are differences from it.
        baseline: The Image as last read from a radio or opened, used for
            the change list before a Write.
        origin: Where ``baseline`` came from.
        path: The Image File it is saved as, or None.
        undo: Older Images, newest last.
        redo: Undone Images, newest last.
    """

    image: Image
    saved: Image
    baseline: Image
    origin: Origin
    path: Optional[str] = None
    undo: tuple[Step, ...] = ()
    redo: tuple[Step, ...] = ()

    @property
    def dirty(self) -> bool:
        """True when there are Unsaved Changes."""
        return self.image != self.saved


def new_document(image: Image, origin: Origin, path: Optional[str] = None) -> Document:
    """Return a Document with no history.

    Args:
        image: The starting Image.
        origin: Where it came from.
        path: Its Image File, if it was opened from one.
    """
    return Document(image=image, saved=image, baseline=image, origin=origin, path=path)


def commit(doc: Document, image: Image, label: str) -> Document:
    """Return the Document after an edit that produced ``image``.

    Args:
        doc: The current Document.
        image: The edited Image.
        label: Words for the Undo menu.

    Returns:
        The new Document; unchanged when the Image is the same.
    """
    if image == doc.image:
        return doc
    history = (doc.undo + (Step(doc.image, label),))[-UNDO_LIMIT:]
    return replace(doc, image=image, undo=history, redo=())


def undo(doc: Document) -> Document:
    """Return the Document with the last edit undone (unchanged if none).

    Args:
        doc: The current Document.
    """
    if not doc.undo:
        return doc
    step = doc.undo[-1]
    return replace(doc, image=step.image, undo=doc.undo[:-1],
                   redo=doc.redo + (Step(doc.image, step.label),))


def redo(doc: Document) -> Document:
    """Return the Document with the last undone edit done again.

    Args:
        doc: The current Document.
    """
    if not doc.redo:
        return doc
    step = doc.redo[-1]
    return replace(doc, image=step.image, redo=doc.redo[:-1],
                   undo=doc.undo + (Step(doc.image, step.label),))


def mark_saved(doc: Document, path: str) -> Document:
    """Return the Document after saving it as ``path``.

    Args:
        doc: The current Document.
        path: The Image File it was saved to.
    """
    return replace(doc, saved=doc.image, path=path)


def set_slots(image: Image, changes: Sequence[tuple[int, Optional[Channel]]]) -> Result[Image]:
    """Return an Image with some slots replaced.

    Args:
        image: The Image to copy.
        changes: (slot, Channel or None for empty) pairs.

    Returns:
        The new Image, or the first Err from encoding.
    """
    memory = image.memory
    for index, slot in changes:
        encoded = encode_slot(memory, index, slot)
        if isinstance(encoded, Err):
            return Err(encoded.kind, f"Channel {index}: {encoded.detail}")
        memory = encoded
    return replace(image, memory=memory)


def _raw_slot(memory: bytes, index: int) -> tuple[bytes, bytes]:
    rec = layout.CHANNEL_BASE + index * layout.CHANNEL_SIZE
    name = layout.NAME_BASE + index * layout.NAME_SIZE
    return memory[rec:rec + layout.CHANNEL_SIZE], memory[name:name + layout.NAME_SIZE]


def _put_raw(memory: bytes, index: int, raw: tuple[bytes, bytes]) -> bytes:
    rec = layout.CHANNEL_BASE + index * layout.CHANNEL_SIZE
    name = layout.NAME_BASE + index * layout.NAME_SIZE
    out = memory[:rec] + raw[0] + memory[rec + layout.CHANNEL_SIZE:]
    return out[:name] + raw[1] + out[name + layout.NAME_SIZE:]


_EMPTY_RAW = (b"\xff" * layout.CHANNEL_SIZE, b"\xff" * layout.NAME_SIZE)


def permute_slots(image: Image, order: Sequence[int]) -> Image:
    """Return an Image whose slot ``i`` holds the old slot ``order[i]``.

    Raw bytes are moved, so unreadable slots and unknown bits move too.
    An entry of -1 makes that slot empty.

    Args:
        image: The Image to copy.
        order: For each of the 128 slots, which old slot to take, or -1.
    """
    old = image.memory
    memory = old
    for index, source in enumerate(order):
        raw = _EMPTY_RAW if source < 0 else _raw_slot(old, source)
        memory = _put_raw(memory, index, raw)
    return replace(image, memory=memory)


def move_order(selected: Sequence[int], step: int) -> Optional[tuple[int, ...]]:
    """Return the slot order that moves the selected slots up or down by one.

    Args:
        selected: Slot numbers chosen, any order.
        step: -1 to move up, +1 to move down.

    Returns:
        The order for `permute_slots`, or None when a slot is already at the edge.
    """
    chosen = sorted(set(selected))
    if not chosen or chosen[0] + step < 0 or chosen[-1] + step >= layout.CHANNEL_COUNT:
        return None
    order = list(range(layout.CHANNEL_COUNT))
    for index in (chosen if step < 0 else reversed(chosen)):
        target = index + step
        order[index], order[target] = order[target], order[index]
    return tuple(order)


def insert_order(at: int, count: int) -> tuple[int, ...]:
    """Return the order that opens ``count`` empty slots at ``at``, pushing the rest down.

    Slots pushed past 127 are dropped; the caller checks they were empty.

    Args:
        at: First slot to empty.
        count: How many empty slots to open.
    """
    return tuple(
        i if i < at else (-1 if i < at + count else i - count)
        for i in range(layout.CHANNEL_COUNT)
    )


def delete_order(selected: Sequence[int]) -> tuple[int, ...]:
    """Return the order that removes slots and closes the gap (empties fill the end).

    Args:
        selected: Slot numbers to remove.
    """
    gone = set(selected)
    kept = [i for i in range(layout.CHANNEL_COUNT) if i not in gone]
    return tuple(kept + [-1] * (layout.CHANNEL_COUNT - len(kept)))


def sort_order(slots: Sequence[Slot], selected: Sequence[int],
               key: Callable[[Channel], tuple[int, str]]) -> tuple[int, ...]:
    """Return the order that sorts the chosen slots among themselves.

    Empty and unreadable slots in the selection go last.

    Args:
        slots: All 128 slots.
        selected: Which slots take part; the others stay put.
        key: Sort key for a Channel.
    """
    chosen = sorted(set(selected))
    channels = [i for i in chosen if isinstance(slots[i], Channel)]
    rest = [i for i in chosen if not isinstance(slots[i], Channel)]
    ranked = sorted(channels, key=lambda i: key(_as_channel(slots[i])))
    order = list(range(layout.CHANNEL_COUNT))
    for target, source in zip(chosen, ranked + rest):
        order[target] = source
    return tuple(order)


def _as_channel(slot: Slot) -> Channel:
    assert isinstance(slot, Channel)
    return slot


def by_frequency(ch: Channel) -> tuple[int, str]:
    """Sort key: RX frequency, then name.

    Args:
        ch: The channel.
    """
    return (ch.rx_hz, ch.name)


def by_name(ch: Channel) -> tuple[int, str]:
    """Sort key: name (ignoring case), then nothing.

    Args:
        ch: The channel.
    """
    return (0, ch.name.lower())


def apply_setting(image: Image, spec: Spec, value: Value) -> Result[Image]:
    """Return an Image with one setting changed.

    Args:
        image: The Image to copy.
        spec: Which setting.
        value: The new value.
    """
    memory = write_setting(image.memory, spec, value)
    return memory if isinstance(memory, Err) else replace(image, memory=memory)


def first_empty(slots: Sequence[Slot], start: int) -> Optional[int]:
    """Return the first empty slot at or after ``start``, or None.

    Args:
        slots: All 128 slots.
        start: Where to start looking.
    """
    return next((i for i in range(start, len(slots)) if slots[i] is None), None)


def slots_of(image: Image) -> tuple[Slot, ...]:
    """Return all 128 slots of an Image.

    Args:
        image: The Image.
    """
    return decode_channels(image.memory)


def changed_slots(before: Image, after: Image) -> tuple[int, ...]:
    """Return slot numbers whose bytes differ between two Images.

    Args:
        before: The older Image.
        after: The newer Image.
    """
    return tuple(i for i in range(layout.CHANNEL_COUNT)
                 if _raw_slot(before.memory, i) != _raw_slot(after.memory, i))


def changed_settings(before: Image, after: Image, specs: Sequence[Spec]) -> tuple[Spec, ...]:
    """Return the settings whose values differ between two Images.

    Args:
        before: The older Image.
        after: The newer Image.
        specs: Which settings to compare.
    """
    return tuple(s for s in specs if read_setting(before.memory, s) != read_setting(after.memory, s))


def slot_at(image: Image, index: int) -> Slot:
    """Return one slot of an Image.

    Args:
        image: The Image.
        index: Slot number.
    """
    return decode_slot(image.memory, index)
