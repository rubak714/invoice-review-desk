# Code written by Claude (AI). Idea and direction: Rubaiya.
"""One invoice at a time, for the small website where anybody can play.

The website runs this Python file inside the browser. There is no second copy of the rules in
JavaScript, because two copies of a rule always start to disagree one day.
"""

from __future__ import annotations

import csv
import io
import json

from reviewdesk.intake import INVOICE_COLUMNS, read_invoices, read_orders
from reviewdesk.models import FileProblem, Invoice
from reviewdesk.money import show
from reviewdesk.rules import Checked, SeenInvoice, check_batch

# Rubaiya explains: These are the three notes on the wall of the website. You can write a letter
# to the shop and try to trick it.
ORDERS_CSV = """po_number,supplier,amount,currency
PO-1,Pencil Palace,120.00,EUR
PO-2,Pizza Corner Bonn,1250.00,EUR
PO-3,Robot Repair Shop,75.50,EUR
"""

# Question, the finding that answers it with a problem, and the answer when all is fine.
QUESTIONS = (
    ("Did we order this?", "UNKNOWN_ORDER", "Yes, the order is on the wall."),
    ("Have I seen this invoice before?", "DUPLICATE_INVOICE", "No, it is new."),
    ("Did somebody already send a bill for this order?", "ORDER_ALREADY_BILLED", "No."),
    ("Is it from the right company?", "SUPPLIER_MISMATCH", "Yes, the same name."),
    ("Is it the same kind of money?", "CURRENCY_MISMATCH", "Yes, the same currency."),
    ("Is it the right amount?", "AMOUNT_MISMATCH", "Yes, to the last cent."),
)


def orders() -> str:
    """The orders on the wall, as JSON for the page."""
    return json.dumps(
        [
            {
                "po_number": order.po_number,
                "supplier": order.supplier,
                "amount": show(order.amount, order.currency),
            }
            for order in _orders().values()
        ]
    )


# Rubaiya explains: It asks one question after the other, so that you can watch it think. A
# computer that only says "no" teaches you nothing.
def play(request: str) -> str:
    """Check one typed invoice against the wall and against the pile of earlier ones."""
    asked = json.loads(request)
    first = "Can I read it?"
    try:
        invoice = _read(asked["invoice"])
    except ValueError as error:
        return json.dumps(
            {"result": "unreadable", "steps": [_step(first, "problem", f"No: {error}.")]}
        )

    pile = [
        SeenInvoice(old["number"], old["supplier"], old["po_number"], old["where"], old["rejected"])
        for old in asked["pile"]
    ]
    checked = check_batch([invoice], _orders(), pile)[0]
    steps = [_step(first, "ok", f"Yes, it says {show(invoice.amount, invoice.currency)}.")]
    return json.dumps(
        {
            "result": "waiting" if checked.findings else "matched",
            "steps": steps + _answers(checked),
        }
    )


def _answers(checked: Checked) -> list[dict[str, str]]:
    """Turn the findings into answers, one for each question."""
    # The app talks about a file. On the website the orders hang on a wall.
    messages = {
        finding.code: finding.message.replace(
            "has no usable row in the purchase order file", "does not hang on the wall"
        )
        for finding in checked.findings
    }
    skipped = set()
    if "UNKNOWN_ORDER" in messages:
        skipped = {
            "ORDER_ALREADY_BILLED",
            "SUPPLIER_MISMATCH",
            "CURRENCY_MISMATCH",
            "AMOUNT_MISMATCH",
        }
    if "DUPLICATE_INVOICE" in messages:
        skipped.add("ORDER_ALREADY_BILLED")
    if "CURRENCY_MISMATCH" in messages:
        skipped.add("AMOUNT_MISMATCH")

    answers = []
    for question, code, fine in QUESTIONS:
        if code in messages:
            answers.append(_step(question, "problem", messages[code]))
        elif code in skipped:
            answers.append(_step(question, "skipped", "Not asked, because of the answer above."))
        else:
            answers.append(_step(question, "ok", fine))
    return answers


def _read(cells: dict[str, str]) -> Invoice:
    """Send the typed text through the real CSV reader, so the website is as strict as the app."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(INVOICE_COLUMNS)
    writer.writerow([cells[column] for column in INVOICE_COLUMNS])
    try:
        invoices, issues = read_invoices(out.getvalue().encode())
    except FileProblem:
        raise ValueError("the invoice is empty") from None
    if issues:
        raise ValueError(issues[0].message)
    return invoices[0]


def _orders():
    return read_orders(ORDERS_CSV.encode())[0]


def _step(question: str, state: str, answer: str) -> dict[str, str]:
    return {"question": question, "state": state, "answer": answer}
