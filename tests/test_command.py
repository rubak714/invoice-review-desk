# Tests written by Claude (AI). Idea and direction: Rubaiya.
from importlib.resources import files

import pytest

from reviewdesk.__main__ import main

SAMPLES = files("reviewdesk") / "sample_data"
ORDERS = str(SAMPLES / "purchase_orders.csv")


def test_check_prints_reasons_and_asks_for_a_person(capsys):
    assert main(["check", str(SAMPLES / "invoices.csv"), ORDERS]) == 1
    printed = capsys.readouterr().out
    assert "Amount does not match. The invoice is 25.00 EUR above the order" in printed
    assert "3 matched, 6 need a person, 0 rows not read" in printed


def test_unreadable_rows_also_need_a_person(capsys):
    assert main(["check", str(SAMPLES / "invoices_with_mistakes.csv"), ORDERS]) == 1
    assert "invoices line 3 could not be read" in capsys.readouterr().out


def test_a_clean_file_returns_zero(tmp_path):
    clean = tmp_path / "clean.csv"
    clean.write_text(
        "invoice_number,supplier,po_number,amount,currency\n"
        "INV-1,Tannenberg Tools,PO-2007,75.25,EUR\n"
    )
    assert main(["check", str(clean), ORDERS]) == 0


@pytest.mark.parametrize("name", ["not_there.csv", "empty.csv"])
def test_a_missing_or_empty_file_returns_two(tmp_path, capsys, name):
    (tmp_path / "empty.csv").write_text("")
    assert main(["check", str(tmp_path / name), ORDERS]) == 2
    assert "Cannot check" in capsys.readouterr().out
