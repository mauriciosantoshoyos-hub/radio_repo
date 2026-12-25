"""Pure planning for multi-channel edits: paste, templates, imports and bulk changes.

Each function returns the (slot, channel) changes to make and how many
were left out, so the shell can tell the user. See spec: Editing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from . import layout
from .channel import Channel, Slot
from .csvio import CsvRow, keep_extras


@dataclass(frozen=True, slots=True)
class Plan:
    """Slots to change.

    Attributes:
        changes: (slot, Channel or None) pairs.
        dropped: How many channels didn't fit past slot 127.
        replaced: How many used slots will be overwritten with something different.
    """

    changes: tuple[tuple[int, Optional[Channel]], ...]
    dropped: int
    replaced: int


def _plan(slots: Sequence[Slot], pairs: Sequence[tuple[int, Channel]]) -> Plan:
    fits = [(i, ch) for i, ch in pairs if 0 <= i < layout.CHANNEL_COUNT]
    replaced = sum(1 for i, ch in fits if slots[i] is not None and slots[i] != ch)
    return Plan(tuple(fits), len(pairs) - len(fits), replaced)


def place_sequence(slots: Sequence[Slot], channels: Sequence[Channel], start: int) -> Plan:
    """Plan putting channels into consecutive slots from ``start``.

    Args:
        slots: All 128 slots now.
        channels: Channels in order.
        start: First slot.
    """
    return _plan(slots, [(start + n, ch) for n, ch in enumerate(channels)])


def place_rows(slots: Sequence[Slot], rows: Sequence[CsvRow], start: Optional[int]) -> Plan:
    """Plan putting imported or pasted rows into slots.

    Args:
        slots: All 128 slots now.
        rows: Rows with their own slot numbers.
        start: None keeps each row's own slot (import); a slot number moves
            the rows so the first lands there, keeping the gaps (paste).
    """
    if not rows:
        return Plan((), 0, 0)
    shift = 0 if start is None else start - min(r.slot for r in rows)

    def merged(row: CsvRow) -> tuple[int, Channel]:
        target = row.slot + shift
        old = slots[target] if 0 <= target < len(slots) else None
        return target, keep_extras(row.channel, old if isinstance(old, Channel) else None)

    return _plan(slots, [merged(r) for r in rows])


def bulk_plan(slots: Sequence[Slot], selected: Sequence[int],
              change: Callable[[Channel], Channel]) -> Plan:
    """Plan one change applied to every selected channel (empty slots are skipped).

    Args:
        slots: All 128 slots now.
        selected: Slot numbers.
        change: What to do to each channel.
    """
    pairs = []
    for i in selected:
        slot = slots[i]
        if isinstance(slot, Channel):
            pairs.append((i, change(slot)))
    return Plan(tuple(pairs), 0, 0)


def clear_plan(selected: Sequence[int]) -> Plan:
    """Plan emptying slots in place.

    Args:
        selected: Slot numbers.
    """
    return Plan(tuple((i, None) for i in sorted(set(selected))), 0, 0)

