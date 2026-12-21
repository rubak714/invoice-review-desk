# Tests written by Claude (AI). Idea and direction: Rubaiya.
from decimal import Decimal

from reviewdesk.models import Invoice, Order
from reviewdesk.rules import SeenInvoice, check_batch

# Rubaiya explains: A test is a question where we already know the answer. If the computer
# suddenly says something else, we know that somebody broke something.
ORDERS = {
    "po1": Order(2, "PO-1", "Acme", Decimal("100.00"), "EUR"),
    "po2": Order(3, "PO-2", "Birch", Decimal("50.00"), "EUR"),
}


def invoice(number="A-1", supplier="Acme", po="PO-1", amount="100.00", currency="EUR", line=2):
    return Invoice(line, number, supplier, po, Decimal(amount), currency)


def codes(*invoices, history=()):
    return [[f.code for f in r.findings] for r in check_batch(invoices, ORDERS, history)]


def test_a_matching_invoice_has_no_findings():
    assert codes(invoice()) == [[]]


def test_spelling_of_references_does_not_matter():
    assert codes(invoice(supplier="  ACME ", po="po 1")) == [[]]


def test_amount_mismatch_says_how_much_and_in_which_direction():
    result = check_batch([invoice(amount="125.00")], ORDERS)[0]
    assert result.findings[0].message == (
        "The invoice is 25.00 EUR above the order: 125.00 EUR instead of 100.00 EUR."
    )
    assert "below" in check_batch([invoice(amount="99.99")], ORDERS)[0].findings[0].message


def test_one_cent_is_a_mismatch():
    assert codes(invoice(amount="100.01")) == [["AMOUNT_MISMATCH"]]


def test_unknown_and_missing_order():
    assert codes(invoice(po="PO-9"), invoice(number="A-2", po="")) == [["UNKNOWN_ORDER"]] * 2


def test_two_invoices_without_an_order_do_not_block_each_other():
    results = codes(invoice(number="A-1", po=""), invoice(number="A-2", po=""))
    assert results == [["UNKNOWN_ORDER"], ["UNKNOWN_ORDER"]]


def test_supplier_mismatch():
    assert codes(invoice(supplier="Acne")) == [["SUPPLIER_MISMATCH"]]


def test_currency_mismatch_does_not_compare_amounts():
    assert codes(invoice(currency="USD", amount="1.00")) == [["CURRENCY_MISMATCH"]]


def test_several_problems_are_all_reported():
    assert codes(invoice(supplier="Birch", amount="1.00")) == [
        ["SUPPLIER_MISMATCH", "AMOUNT_MISMATCH"]
    ]


def test_duplicate_in_the_same_file_names_the_first_line():
    results = check_batch([invoice(line=2), invoice(number="a 1", line=5)], ORDERS)
    assert [f.code for f in results[1].findings] == ["DUPLICATE_INVOICE"]
    assert "this upload, line 2" in results[1].findings[0].message


def test_same_number_from_another_supplier_is_not_a_duplicate():
    assert codes(invoice(), invoice(supplier="Birch", po="PO-2", amount="50.00")) == [[], []]


def test_a_new_number_for_a_billed_order_is_flagged():
    assert codes(invoice(), invoice(number="A-2")) == [[], ["ORDER_ALREADY_BILLED"]]


def test_history_from_earlier_uploads_counts():
    old = SeenInvoice("A-1", "Acme", "PO-1", "upload 1, line 2", rejected=False)
    assert codes(invoice(), history=[old]) == [["DUPLICATE_INVOICE"]]
    assert codes(invoice(number="A-2"), history=[old]) == [["ORDER_ALREADY_BILLED"]]


def test_a_rejected_invoice_leaves_room_for_a_corrected_one():
    old = SeenInvoice("A-1", "Acme", "PO-1", "upload 1, line 2", rejected=True)
    assert codes(invoice(number="A-1b"), history=[old]) == [[]]
    # The same number again still goes to a person, with the earlier rejection in the message.
    result = check_batch([invoice()], ORDERS, [old])[0]
    assert "rejected there" in result.findings[0].message


def test_an_unknown_order_comes_with_a_suggestion_when_one_fits():
    result = check_batch([invoice(po="PO-7")], ORDERS)[0]
    assert result.order is None
    assert "Same supplier and amount: PO-1." in result.findings[0].message


def test_no_suggestion_when_the_amount_or_the_supplier_is_different():
    for odd in (invoice(po="", amount="99.00"), invoice(po="", supplier="Birch")):
        assert "Same supplier" not in check_batch([odd], ORDERS)[0].findings[0].message
