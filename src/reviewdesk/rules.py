# Code written by Claude (AI). Idea and direction: Rubaiya.
"""The checks. Plain Python with no web and no database, so every rule is easy to test.

An invoice with no findings matched its order. An invoice with one or more findings waits for
a person. A finding always says what was compared, because "error" helps nobody.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from reviewdesk.models import Invoice, Order, name_key, reference_key
from reviewdesk.money import show

# Rubaiya explains: This is the heart of the project. Imagine a careful friend who holds the
# letter in one hand and our order in the other, and compares them line by line.
TITLES = {
    "UNKNOWN_ORDER": "No matching order",
    "DUPLICATE_INVOICE": "Possible duplicate",
    "ORDER_ALREADY_BILLED": "Order already billed",
    "SUPPLIER_MISMATCH": "Different supplier",
    "CURRENCY_MISMATCH": "Different currency",
    "AMOUNT_MISMATCH": "Amount does not match",
}


@dataclass(frozen=True)
class Finding:
    """One reason why a person should look at an invoice."""

    # A short name for the computer, like AMOUNT_MISMATCH.
    code: str
    # A full sentence for the person.
    message: str


@dataclass(frozen=True)
class SeenInvoice:
    """An invoice from an earlier upload, with only what the duplicate checks need."""

    number: str
    supplier: str
    po_number: str
    # For example "upload 1, line 2", so that you can go and look.
    where: str
    # Did a person already say no to it?
    rejected: bool


@dataclass(frozen=True)
class Checked:
    """An invoice, the order it was compared with, and everything that was found."""

    invoice: Invoice
    # None means: we found no order for this invoice.
    order: Order | None
    findings: tuple[Finding, ...]


# Rubaiya explains: The friend also has a notebook. After every letter, a line goes into it. If
# the same letter comes again, the friend looks into the notebook and says "wait, I know this
# one".
def check_batch(
    invoices: Iterable[Invoice], orders: Mapping[str, Order], history: Iterable[SeenInvoice] = ()
) -> list[Checked]:
    """Check invoices in file order against the orders and everything seen before."""
    # Page one of the notebook: letters we already know, and where we saw them.
    seen: dict[tuple[str, str], str] = {}
    # Page two: orders that somebody already sent a letter for.
    billed: dict[str, str] = {}
    # First copy the old letters into the notebook.
    for old in history:
        suffix = " and rejected there" if old.rejected else ""
        seen.setdefault(_identity(old.supplier, old.number), old.where + suffix)
        # A rejected invoice did not use up its order, so a corrected one may follow.
        if not old.rejected:
            billed.setdefault(reference_key(old.po_number), f"{old.number} ({old.where})")

    # Here come the answers, one for each invoice.
    results = []
    # Now the new letters, one after the other.
    for invoice in invoices:
        # Company plus number. This is like the fingerprint of the letter.
        identity = _identity(invoice.supplier, invoice.number)
        order_key = reference_key(invoice.po_number)
        # Look at the wall: is there a note for it?
        order = orders.get(order_key)
        # An empty list. If it stays empty, all is fine.
        findings = []

        # Duplicates come first. A wrong amount costs the difference, but a duplicate costs
        # everything again.
        if identity in seen:
            findings.append(
                Finding(
                    "DUPLICATE_INVOICE",
                    f"{invoice.supplier} already sent invoice {invoice.number}: "
                    f"seen in {seen[identity]}.",
                )
            )
        # A new number, but for an order that already had a letter. That is strange too.
        elif order and order_key in billed:
            findings.append(
                Finding(
                    "ORDER_ALREADY_BILLED",
                    f"Order {order.po_number} was already billed by invoice {billed[order_key]}.",
                )
            )
        # Now compare name, currency and amount.
        findings.extend(_compare(invoice, order, orders))

        # Keep the letter together with everything we found.
        results.append(Checked(invoice, order, tuple(findings)))
        # Then write this letter into the notebook, for the letters that come after it.
        where = f"this upload, line {invoice.line}"
        seen.setdefault(identity, where)
        billed.setdefault(order_key, f"{invoice.number} ({where})")
    return results


def _identity(supplier: str, number: str) -> tuple[str, str]:
    """Two suppliers may both send an invoice number 1, so the supplier is part of the identity."""
    return name_key(supplier), reference_key(number)


# Rubaiya explains: Somebody wrote the wrong order number? Then the friend says "maybe you mean
# this one". But only maybe. A person has to say yes.
def _suggestion(invoice: Invoice, orders: Mapping[str, Order]) -> str:
    """Name the orders that would fit, because most unknown orders are only typing mistakes.

    It stays a suggestion. Picking the order for the person would hide the mistake.
    """
    # Look for orders with the same company, the same amount and the same money.
    fits = [
        order.po_number
        for order in orders.values()
        if name_key(order.supplier) == name_key(invoice.supplier)
        and (order.amount, order.currency) == (invoice.amount, invoice.currency)
    ]
    # Show three at most. A long list would not help anybody.
    return f" Same supplier and amount: {', '.join(fits[:3])}." if fits else ""


# Rubaiya explains: Look at the messages. They never say only "wrong". They say what the letter
# says, what the order says, and how far apart they are.
def _compare(invoice: Invoice, order: Order | None, orders: Mapping[str, Order]) -> list[Finding]:
    """Compare one invoice with its order, field by field."""
    # The letter does not say which order it means.
    if not invoice.po_number:
        text = "The invoice does not name a purchase order."
        return [Finding("UNKNOWN_ORDER", text + _suggestion(invoice, orders))]
    # It names an order, but we never wrote such a note.
    if order is None:
        return [
            Finding(
                "UNKNOWN_ORDER",
                f"Order {invoice.po_number} has no usable row in the purchase order file."
                + _suggestion(invoice, orders),
            )
        ]

    # There is an order, so now we can compare. One letter can have two problems.
    findings = []
    # Is it really the company we ordered from?
    if name_key(invoice.supplier) != name_key(order.supplier):
        findings.append(
            Finding(
                "SUPPLIER_MISMATCH",
                f"The invoice is from {invoice.supplier}, "
                f"but order {order.po_number} went to {order.supplier}.",
            )
        )
    # Is it the same kind of money?
    if invoice.currency != order.currency:
        # 100 USD minus 100 EUR is not zero, so there is no amount comparison in this case.
        findings.append(
            Finding(
                "CURRENCY_MISMATCH",
                f"The invoice is in {invoice.currency}, but the order is in {order.currency}.",
            )
        )
    # Every cent counts here. I prefer to start strict, and a company can relax this later.
    elif invoice.amount != order.amount:
        # How far apart are they?
        difference = invoice.amount - order.amount
        # Too much or too little? Say it in a word, so that nobody has to calculate.
        direction = "above" if difference > 0 else "below"
        findings.append(
            Finding(
                "AMOUNT_MISMATCH",
                f"The invoice is {show(abs(difference), invoice.currency)} {direction} the order: "
                f"{show(invoice.amount, invoice.currency)} instead of "
                f"{show(order.amount, order.currency)}.",
            )
        )
    return findings
