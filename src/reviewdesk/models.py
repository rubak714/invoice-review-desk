# Code written by Claude (AI). Idea and direction: Rubaiya.
"""The records that the readers, the rules and the database share."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

MAX_CELL = 120


class FileProblem(ValueError):
    """The file as a whole cannot be used. The message is written for the person uploading."""


@dataclass(frozen=True)
class Invoice:
    """One readable row of the invoice file."""

    line: int
    number: str
    supplier: str
    po_number: str  # may be empty: the rules flag that, because a person has to find the order
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Order:
    """One readable row of the purchase order file."""

    line: int
    po_number: str
    supplier: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class RowIssue:
    """A row that could not be read, and the reason."""

    file: str
    line: int
    message: str


def reference_key(text: str) -> str:
    """Compare numbers the way a person does: "INV-1001", "inv 1001" and "INV1001" are equal."""
    return "".join(char for char in text.casefold() if char.isalnum())


def name_key(text: str) -> str:
    """Compare supplier names without caring about capital letters or extra spaces."""
    return " ".join(text.casefold().split())
