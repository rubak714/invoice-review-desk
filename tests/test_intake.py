# Tests written by Claude (AI). Idea and direction: Rubaiya.
import random
from decimal import Decimal
from importlib.resources import files

import pytest

from reviewdesk.intake import MAX_ROWS, read_invoices, read_orders
from reviewdesk.models import FileProblem

# Rubaiya explains: We also give it broken files on purpose. It is better to break it ourselves
# than to wait until somebody else does.
HEADER = "invoice_number,supplier,po_number,amount,currency\n"
ORDERS = "po_number,supplier,amount,currency\n"


def messages(issues):
    return {issue.line: issue.message for issue in issues}


def test_reads_a_simple_file():
    invoices, issues = read_invoices((HEADER + "A-1,Acme,PO-1,12.50,eur\n").encode())
    assert issues == []
    assert (invoices[0].number, invoices[0].amount) == ("A-1", Decimal("12.50"))
    assert (invoices[0].currency, invoices[0].line) == ("EUR", 2)


def test_reads_what_german_excel_saves():
    text = "Invoice Number;Supplier;PO Number;Amount;Currency\r\nA-1;Müller;PO-1;1.234,56;EUR\r\n"
    for encoding in ("utf-8-sig", "cp1252"):
        invoices, issues = read_invoices(text.encode(encoding))
        assert issues == []
        assert (invoices[0].supplier, invoices[0].amount) == ("Müller", Decimal("1234.56"))


def test_a_bad_row_is_reported_and_the_good_rows_survive():
    rows = "A-1,Acme,PO-1,12.50,EUR\nA-2,Acme,PO-1,abc,EUR\n\n,Acme,PO-1,1.00,EUR\n"
    rows += "A-4,Acme,PO-1,1.00,JPY\n---,Acme,PO-1,1.00,EUR\n"
    invoices, issues = read_invoices((HEADER + rows).encode())
    assert [invoice.number for invoice in invoices] == ["A-1"]
    found = messages(issues)
    assert list(found) == [3, 5, 6, 7]
    assert "not a number" in found[3]
    assert "invoice_number is empty" in found[5]
    assert "JPY" in found[6]
    assert "no letters or digits" in found[7]


def test_an_unquoted_thousands_comma_never_becomes_a_wrong_amount():
    invoices, issues = read_invoices((HEADER + "A-1,Acme,PO-1,1,250.00,EUR\n").encode())
    assert invoices == []
    assert "expected 5 cells but found 6" in issues[0].message


def test_a_short_row_and_a_very_long_cell_are_reported():
    rows = f"A-1,Acme\nA-2,{'x' * 121},PO-1,1.00,EUR\n"
    _, issues = read_invoices((HEADER + rows).encode())
    assert "found 2" in messages(issues)[2]
    assert "longer than" in messages(issues)[3]


def test_an_invoice_without_an_order_number_is_kept_for_the_rules():
    invoices, issues = read_invoices((HEADER + "A-1,Acme,,1.00,EUR\n").encode())
    assert issues == []
    assert invoices[0].po_number == ""


def test_an_order_listed_twice_is_not_used_at_all():
    rows = "PO-1,Acme,10.00,EUR\nPO-2,Acme,20.00,EUR\npo 1,Acme,99.00,EUR\n"
    orders, issues = read_orders((ORDERS + rows).encode())
    assert list(orders) == ["po2"]
    assert list(messages(issues)) == [2, 4]


def test_unreadable_order_rows_are_reported():
    orders, issues = read_orders((ORDERS + "PO-1,Acme,1.234,EUR\nPO-2,Acme\n").encode())
    assert orders == {}
    assert "two ways" in messages(issues)[2]
    assert "found 2" in messages(issues)[3]


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", "is empty"),
        (b"PK\x03\x04\x00\x00", "not a text file"),
        (b"\x81\x8d", "text encoding"),
        (b"supplier,amount\nAcme,1.00\n", "no column named invoice_number, po_number, currency"),
        (HEADER.encode(), "no rows"),
        (HEADER.replace("\n", ",amount\n").encode(), "same name"),
        ((HEADER + 'A-1,"Acme,PO-1,1.00,EUR\n').encode(), "not a valid CSV"),
        ((HEADER + "A,B,C,1.00,EUR\n" * (MAX_ROWS + 1)).encode(), "more than"),
    ],
)
def test_an_unusable_file_is_refused_with_a_reason(data, reason):
    with pytest.raises(FileProblem, match=reason):
        read_invoices(data)


def test_an_xml_invoice_takes_the_same_door():
    data = (files("reviewdesk") / "sample_data" / "einvoice_ubl.xml").read_bytes()
    invoices, issues = read_invoices(data)
    assert ([invoice.number for invoice in invoices], issues) == (["INV-4001"], [])


def test_damaged_files_never_crash_the_reader():
    """Break a good file in random places. Every result must be rows or a clear FileProblem."""
    dice = random.Random(2026)
    folder = files("reviewdesk") / "sample_data"
    for name in ("invoices.csv", "einvoice_ubl.xml"):
        good = (folder / name).read_bytes()
        for _ in range(500):
            broken = bytearray(good)
            for _ in range(dice.randint(1, 8)):
                broken[dice.randrange(len(broken))] = dice.randrange(256)
            try:
                invoices, issues = read_invoices(bytes(broken))
            except FileProblem:
                continue
            assert invoices or issues
