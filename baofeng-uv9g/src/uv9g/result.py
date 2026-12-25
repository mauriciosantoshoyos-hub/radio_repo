"""Errors as values: a small typed error and result helpers.

Expected failures (bad input, radio not answering, unreadable file) are
returned as `Err` values. Exceptions are kept for bugs only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeVar, Union

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Err:
    """An expected failure.

    Attributes:
        kind: Short machine-readable name, such as ``no_response``.
        detail: One plain sentence a person can read.
    """

    kind: str
    detail: str


Result = Union[T, Err]


def is_err(value: object) -> bool:
    """Return True when the value is an `Err`.

    Args:
        value: Any result value.
    """
    return isinstance(value, Err)
