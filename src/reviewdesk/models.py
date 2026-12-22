# Code written by Claude (AI). Idea and direction: Rubaiya.
"""The records that the readers, the rules and the database share."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

# No name and no number needs more letters than this.
MAX_CELL = 120


class FileProblem(ValueError):
    """The file as a whole cannot be used. The message is written for the person uploading."""


# Rubaiya explains: An invoice is a letter that says "please pay me". This is the little form
# where the computer writes down what the letter says. "frozen" means written with a pen: nobody
# can change it later.
@dataclass(frozen=True)
class Invoice:
    """One readable row of the invoice file."""

    # The line in the file, so that you can find it again.
    line: int
    # The number the company gave to its letter.
    number: str
    # Who wants the money.
    supplier: str
    po_number: str  # may be empty: the rules flag that, because a person has to find the order
    # How much they want.
    amount: Decimal
    # And in which money.
    currency: str


# Rubaiya explains: An order is our own note: "we asked for this, and it costs that much".
# Without this note, nobody could say if the letter is right.
@dataclass(frozen=True)
class Order:
    """One readable row of the purchase order file."""

    # An order has a line in its file too.
    line: int
    po_number: str
    # Who we ordered from.
    supplier: str
    # What we agreed to pay.
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class RowIssue:
    """A row that could not be read, and the reason."""

    # In which of the two files the trouble is.
    file: str
    line: int
    # What is wrong, in words a person can use.
    message: str


# Rubaiya explains: You know that "Room 12" and "room-12" are the same room. A computer does
# not. So it first removes everything that is only decoration.
def reference_key(text: str) -> str:
    """Compare numbers the way a person does: "INV-1001", "inv 1001" and "INV1001" are equal."""
    # Make all letters small, and keep only letters and digits.
    return "".join(char for char in text.casefold() if char.isalnum())


def name_key(text: str) -> str:
    """Compare supplier names without caring about capital letters or extra spaces."""
    # Make all letters small, and turn many spaces into one.
    return " ".join(text.casefold().split())
