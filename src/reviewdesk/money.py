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
# A simple price: 120 or 120.50 or 120,50.
PLAIN = re.compile(r"[0-9]+(?:[.,][0-9]{1,2})?")
# A big German price: dots between the thousands, a comma before the cents.
GERMAN = re.compile(r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}")
# A big English price: exactly the other way round.
ENGLISH = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{1,2}")
# The troublemaker: 1.234 or 1,234. Nobody can be sure what it means.
AMBIGUOUS = re.compile(r"[0-9]{1,3}(?:[.,][0-9]{3})+")

# Every supported currency has exactly two decimals, so cents are always exact.
CURRENCIES = ("EUR", "USD", "GBP", "CHF")
# Ten million is far above any invoice this small desk should ever see.
LARGEST_AMOUNT = Decimal("10000000")


# Rubaiya explains: Think of a friend who says "one point two three four". Is it a little more
# than one, or more than a thousand? You would ask your friend. This function asks too.
def parse_amount(text: str) -> Decimal:
    """Turn a written amount into an exact Decimal, or explain why it cannot be read."""
    # Cut away empty space at both ends, like peeling an orange.
    raw = text.strip()
    # A minus means money comes back. That is a credit note, and this app does not know them.
    if raw.startswith("-"):
        raise ValueError(f'amount "{raw}" is negative, and credit notes are not supported')
    # Two meanings? Then we stop and ask, and we say how to write it better.
    if AMBIGUOUS.fullmatch(raw):
        raise ValueError(
            f'amount "{raw}" can be read in two ways, please write the cents, for example 1234.00'
        )
    # German: remove the dots first, then turn the comma into a dot.
    if GERMAN.fullmatch(raw):
        raw = raw.replace(".", "").replace(",", ".")
    # English: only the commas have to go. The dot is already right.
    elif ENGLISH.fullmatch(raw):
        raw = raw.replace(",", "")
    # Simple: at most one comma, and it becomes a dot.
    elif PLAIN.fullmatch(raw):
        raw = raw.replace(",", ".")
    # No shape fits, so this is not a price. "twelve" lands here.
    else:
        raise ValueError(f'amount "{raw}" is not a number this tool can read')

    # Only now the text becomes a number. I chose Decimal, because it does not lose a cent.
    return _in_range(Decimal(raw))


def parse_plain_amount(text: str) -> Decimal:
    """An amount from an XML invoice. The standard allows only a dot, so nothing is unclear."""
    # The same peeling as above.
    raw = text.strip()
    # Digits, and maybe one dot. Nothing else gets through.
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", raw):
        raise ValueError(f'amount "{raw}" is not a plain number')
    amount = Decimal(raw)
    # Money that comes back is a job for another day.
    if amount < 0:
        raise ValueError(f'amount "{raw}" is negative, and credit notes are not supported')
    # Half a cent does not exist in your pocket, so it does not exist here.
    if amount != round(amount, 2):
        raise ValueError(f'amount "{raw}" has more than two decimals')
    return _in_range(amount)


def _in_range(amount: Decimal) -> Decimal:
    """The limits are the same, no matter which file the amount came from."""
    # An invoice over nothing is a mistake, not a present.
    if amount == 0:
        raise ValueError("amount is zero")
    # So big? Probably somebody lost a comma.
    if amount > LARGEST_AMOUNT:
        raise ValueError(f"amount is above the limit of {LARGEST_AMOUNT:,}")
    return amount


# Rubaiya explains: Here we count in cents, like counting coins. Coins are whole things, so
# nothing gets lost on the way.
def to_cents(amount: Decimal) -> int:
    """Whole cents for the database. SQLite has no exact decimal type, but integers are exact."""
    # 12.50 euros become 1250 cents.
    return int(amount * 100)


def from_cents(cents: int) -> Decimal:
    """Cents from the database back to a Decimal with two places."""
    # And 1250 cents become 12.50 euros again.
    return Decimal(cents) / 100


def show(amount: Decimal, currency: str) -> str:
    """One format for every screen and message, for example 1,234.50 EUR."""
    # The .2f means: always show two places for the cents.
    return f"{amount:,.2f} {currency}"
