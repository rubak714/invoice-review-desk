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

    code: str
    message: str


@dataclass(frozen=True)
class SeenInvoice:
    """An invoice from an earlier upload, with only what the duplicate checks need."""

    number: str
    supplier: str
    po_number: str
    where: str
    rejected: bool


@dataclass(frozen=True)
class Checked:
    """An invoice, the order it was compared with, and everything that was found."""

    invoice: Invoice
    order: Order | None
    findings: tuple[Finding, ...]


# Rubaiya explains: The friend also has a notebook. After every letter, a line goes into it. If
# the same letter comes again, the friend looks into the notebook and says "wait, I know this
# one".
def check_batch(
    invoices: Iterable[Invoice], orders: Mapping[str, Order], history: Iterable[SeenInvoice] = ()
) -> list[Checked]:
    """Check invoices in file order against the orders and everything seen before."""
    seen: dict[tuple[str, str], str] = {}
    billed: dict[str, str] = {}
    for old in history:
        suffix = " and rejected there" if old.rejected else ""
        seen.setdefault(_identity(old.supplier, old.number), old.where + suffix)
        # A rejected invoice did not use up its order, so a corrected one may follow.
        if not old.rejected:
            billed.setdefault(reference_key(old.po_number), f"{old.number} ({old.where})")

    results = []
    for invoice in invoices:
        identity = _identity(invoice.supplier, invoice.number)
        order_key = reference_key(invoice.po_number)
        order = orders.get(order_key)
        findings = []

        if identity in seen:
            findings.append(
                Finding(
                    "DUPLICATE_INVOICE",
                    f"{invoice.supplier} already sent invoice {invoice.number}: "
                    f"seen in {seen[identity]}.",
                )
            )
        elif order and order_key in billed:
            findings.append(
                Finding(
                    "ORDER_ALREADY_BILLED",
                    f"Order {order.po_number} was already billed by invoice {billed[order_key]}.",
                )
            )
        findings.extend(_compare(invoice, order, orders))

        results.append(Checked(invoice, order, tuple(findings)))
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
    fits = [
        order.po_number
        for order in orders.values()
        if name_key(order.supplier) == name_key(invoice.supplier)
        and (order.amount, order.currency) == (invoice.amount, invoice.currency)
    ]
    return f" Same supplier and amount: {', '.join(fits[:3])}." if fits else ""


# Rubaiya explains: Look at the messages. They never say only "wrong". They say what the letter
# says, what the order says, and how far apart they are.
def _compare(invoice: Invoice, order: Order | None, orders: Mapping[str, Order]) -> list[Finding]:
    """Compare one invoice with its order, field by field."""
    if not invoice.po_number:
        text = "The invoice does not name a purchase order."
        return [Finding("UNKNOWN_ORDER", text + _suggestion(invoice, orders))]
    if order is None:
        return [
            Finding(
                "UNKNOWN_ORDER",
                f"Order {invoice.po_number} has no usable row in the purchase order file."
                + _suggestion(invoice, orders),
            )
        ]

    findings = []
    if name_key(invoice.supplier) != name_key(order.supplier):
        findings.append(
            Finding(
                "SUPPLIER_MISMATCH",
                f"The invoice is from {invoice.supplier}, "
                f"but order {order.po_number} went to {order.supplier}.",
            )
        )
    if invoice.currency != order.currency:
        # 100 USD minus 100 EUR is not zero, so there is no amount comparison in this case.
        findings.append(
            Finding(
                "CURRENCY_MISMATCH",
                f"The invoice is in {invoice.currency}, but the order is in {order.currency}.",
            )
        )
    elif invoice.amount != order.amount:
        difference = invoice.amount - order.amount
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
