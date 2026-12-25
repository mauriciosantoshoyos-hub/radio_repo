"""Errors as values (see spec: Errors)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeVar, Union

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Err:
    """An expected failure.

    Attributes:
        kind: Short machine-readable reason, such as ``bad_size`` or ``no_reply``.
        msg: A sentence a person can read.
    """

    kind: str
    msg: str


Result = Union[T, Err]


def is_err(value: object) -> bool:
    """Return True when value is an Err.

    Args:
        value: Any result value.
    """
    return isinstance(value, Err)
