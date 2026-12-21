# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Read money from text without ever guessing.

Why this file exists: a German file writes 1.234,56 and an English file writes 1,234.56.
Both are fine. But "1.234" could mean one euro and a bit, or more than a thousand euros.
A tool that guesses here is wrong by a factor of 1,000, so this one asks a person instead.
"""

from __future__ import annotations

import re
from decimal import Decimal

# Rubaiya explains: These are four shapes of numbers, like the holes in a shape sorting toy. A
# price has to fit through one of the first three. If it only fits the fourth one, it has two
# meanings.
PLAIN = re.compile(r"[0-9]+(?:[.,][0-9]{1,2})?")
GERMAN = re.compile(r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}")
ENGLISH = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{1,2}")
AMBIGUOUS = re.compile(r"[0-9]{1,3}(?:[.,][0-9]{3})+")

# Every supported currency has exactly two decimals, so cents are always exact.
CURRENCIES = ("EUR", "USD", "GBP", "CHF")
LARGEST_AMOUNT = Decimal("10000000")


# Rubaiya explains: Think of a friend who says "one point two three four". Is it a little more
# than one, or more than a thousand? You would ask your friend. This function asks too.
def parse_amount(text: str) -> Decimal:
    """Turn a written amount into an exact Decimal, or explain why it cannot be read."""
    raw = text.strip()
    if raw.startswith("-"):
        raise ValueError(f'amount "{raw}" is negative, and credit notes are not supported')
    if AMBIGUOUS.fullmatch(raw):
        raise ValueError(
            f'amount "{raw}" can be read in two ways, please write the cents, for example 1234.00'
        )
    if GERMAN.fullmatch(raw):
        raw = raw.replace(".", "").replace(",", ".")
    elif ENGLISH.fullmatch(raw):
        raw = raw.replace(",", "")
    elif PLAIN.fullmatch(raw):
        raw = raw.replace(",", ".")
    else:
        raise ValueError(f'amount "{raw}" is not a number this tool can read')

    return _in_range(Decimal(raw))


def parse_plain_amount(text: str) -> Decimal:
    """An amount from an XML invoice. The standard allows only a dot, so nothing is unclear."""
    raw = text.strip()
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", raw):
        raise ValueError(f'amount "{raw}" is not a plain number')
    amount = Decimal(raw)
    if amount < 0:
        raise ValueError(f'amount "{raw}" is negative, and credit notes are not supported')
    if amount != round(amount, 2):
        raise ValueError(f'amount "{raw}" has more than two decimals')
    return _in_range(amount)


def _in_range(amount: Decimal) -> Decimal:
    """The limits are the same, no matter which file the amount came from."""
    if amount == 0:
        raise ValueError("amount is zero")
    if amount > LARGEST_AMOUNT:
        raise ValueError(f"amount is above the limit of {LARGEST_AMOUNT:,}")
    return amount


# Rubaiya explains: Here we count in cents, like counting coins. Coins are whole things, so
# nothing gets lost on the way.
def to_cents(amount: Decimal) -> int:
    """Whole cents for the database. SQLite has no exact decimal type, but integers are exact."""
    return int(amount * 100)


def from_cents(cents: int) -> Decimal:
    """Cents from the database back to a Decimal with two places."""
    return Decimal(cents) / 100


def show(amount: Decimal, currency: str) -> str:
    """One format for every screen and message, for example 1,234.50 EUR."""
    return f"{amount:,.2f} {currency}"
