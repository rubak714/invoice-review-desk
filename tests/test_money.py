# Tests written by Claude (AI). Idea and direction: Rubaiya.
import random
from decimal import Decimal

import pytest

from reviewdesk.money import from_cents, parse_amount, parse_plain_amount, show, to_cents


# Rubaiya explains: Here the computer gets a lot of prices to read, easy ones and nasty ones.
# The nasty ones are more useful.
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("120", "120"),
        ("120.5", "120.5"),
        (" 120,00 ", "120.00"),
        ("1.234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1.234.567,89", "1234567.89"),
        ("0.01", "0.01"),
        ("10000000", "10000000"),
    ],
)
def test_german_and_english_amounts(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["1.234", "1,234", "12.000"])
def test_an_amount_with_two_meanings_is_refused(text):
    with pytest.raises(ValueError, match="two ways"):
        parse_amount(text)


@pytest.mark.parametrize(
    "text",
    ["", "twelve", "1e5", "NaN", "Infinity", "12.345,6,7", "1.23.456", "0", "0.00", "-5"]
    + ["120 EUR", "+5", "1234.567", "10000000.01", "١٢"],
)
def test_everything_else_is_refused(text):
    with pytest.raises(ValueError):
        parse_amount(text)


def test_cents_are_exact_where_floats_are_not():
    assert 0.1 + 0.2 != 0.3
    assert parse_amount("0.10") + parse_amount("0.20") == parse_amount("0.30")
    for text in ("0.29", "1.15", "120.10", "9999999.99"):
        assert from_cents(to_cents(Decimal(text))) == Decimal(text)


def test_one_display_format():
    assert show(Decimal("1234.5"), "EUR") == "1,234.50 EUR"


def test_xml_amounts_are_strict_but_never_ambiguous():
    assert parse_plain_amount(" 1275.00 ") == Decimal("1275")
    assert parse_plain_amount("12.5000") == Decimal("12.5")
    for text in ("1.234", "1,50", "-5.00", "0.00", "", "1e3", "99999999"):
        with pytest.raises(ValueError):
            parse_plain_amount(text)


def test_every_amount_survives_german_and_english_writing():
    """Thousands of amounts, written both ways and read back. The seed keeps the run repeatable."""
    dice = random.Random(2026)
    for _ in range(5000):
        amount = from_cents(dice.randint(1, 1_000_000_000))
        english = f"{amount:,.2f}"
        german = english.translate(str.maketrans(",.", ".,"))
        assert parse_amount(english) == parse_amount(german) == amount
