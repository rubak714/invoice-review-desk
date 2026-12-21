# Tests written by Claude (AI). Idea and direction: Rubaiya.
from decimal import Decimal
from importlib.resources import files
from pathlib import Path

import pytest

from reviewdesk.einvoice import looks_like_xml, read_xml_invoice
from reviewdesk.models import FileProblem

UBL = (files("reviewdesk") / "sample_data" / "einvoice_ubl.xml").read_bytes()
CII = (Path(__file__).parent / "files" / "einvoice_cii.xml").read_bytes()


def test_reads_the_ubl_dialect():
    invoice = read_xml_invoice(UBL)
    assert (invoice.number, invoice.supplier) == ("INV-4001", "Kiesel IT Hardware")
    assert (invoice.po_number, invoice.currency) == ("PO-2004", "EUR")
    assert invoice.amount == Decimal("2449.90")


def test_reads_the_cii_dialect():
    invoice = read_xml_invoice(CII)
    assert (invoice.number, invoice.supplier) == ("INV-4002", "Tannenberg Tools")
    assert (invoice.po_number, invoice.amount) == ("PO-2007", Decimal("75.25"))


def test_xml_is_recognised_by_its_content():
    assert looks_like_xml(UBL)
    assert looks_like_xml(b"\xef\xbb\xbf \n<Invoice/>")
    assert not looks_like_xml(b"invoice_number,supplier\n")


def test_an_order_number_may_be_missing_because_the_rules_handle_it():
    assert read_xml_invoice(UBL.replace(b"PO-2004", b"")).po_number == ""


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        (b"INV-4001", b"", "no invoice number"),
        (b"INV-4001", b"---", "no letters or digits"),
        (b"Kiesel IT Hardware", b" ", "no name of the supplier"),
        (b"Kiesel IT Hardware", b"x" * 121, "longer than"),
        (b">EUR<", b">JPY<", "JPY"),
        (b"2449.90</cbc:TaxInc", b"-1.00</cbc:TaxInc", "negative"),
        (b"TaxInclusiveAmount", b"OtherAmount", "no total with VAT"),
        (b">380<", b">381<", "credit note"),
        (b"xsd:Invoice-2", b"xsd:Reminder-2", "not an invoice"),
        (b"</Invoice>", b"", "not valid XML"),
        (b"UTF-8", b"klingon", "not valid XML"),
    ],
)
def test_an_unusable_invoice_is_refused_with_a_reason(old, new, reason):
    assert old in UBL
    with pytest.raises(FileProblem, match=reason):
        read_xml_invoice(UBL.replace(old, new))


def test_the_separate_credit_note_document_is_recognised():
    note = b'<CreditNote xmlns="urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"/>'
    with pytest.raises(FileProblem, match="credit note"):
        read_xml_invoice(note)


def test_a_document_type_is_refused_before_anything_is_expanded():
    attack = b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><x>&b;</x>'
    with pytest.raises(FileProblem, match="DOCTYPE"):
        read_xml_invoice(attack)
