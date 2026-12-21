# Tests written by Claude (AI). Idea and direction: Rubaiya.
import json

import pytest

from reviewdesk import playground

GOOD = {
    "invoice_number": "INV-1",
    "supplier": "Pencil Palace",
    "po_number": "PO-1",
    "amount": "120.00",
    "currency": "EUR",
}


def play(pile=(), **changes):
    answer = playground.play(json.dumps({"invoice": GOOD | changes, "pile": list(pile)}))
    return json.loads(answer)


def states(answer):
    return [step["state"] for step in answer["steps"]]


def test_three_orders_hang_on_the_wall():
    assert [order["po_number"] for order in json.loads(playground.orders())] == [
        "PO-1",
        "PO-2",
        "PO-3",
    ]


def test_a_good_invoice_passes_every_question():
    answer = play()
    assert answer["result"] == "matched"
    assert states(answer) == ["ok"] * 7


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"amount": "145.00"}, ["ok"] * 6 + ["problem"]),
        ({"currency": "USD"}, ["ok"] * 5 + ["problem", "skipped"]),
        ({"supplier": "Pencil Place"}, ["ok"] * 4 + ["problem", "ok", "ok"]),
        ({"po_number": "PO-9"}, ["ok", "problem", "ok"] + ["skipped"] * 4),
    ],
)
def test_each_trick_is_caught_at_its_own_question(changes, expected):
    answer = play(**changes)
    assert answer["result"] == "waiting"
    assert states(answer) == expected


def test_the_pile_is_remembered():
    old = {"number": "INV-1", "supplier": "Pencil Palace", "po_number": "PO-1"}
    old |= {"where": "your pile, number 1", "rejected": False}
    assert states(play([old]))[2:4] == ["problem", "skipped"]
    assert states(play([old], invoice_number="INV-2"))[2:4] == ["ok", "problem"]
    assert play([old | {"rejected": True}], invoice_number="INV-2")["result"] == "matched"


@pytest.mark.parametrize("amount", ["1.234", "lots", "", "-5"])
def test_an_unreadable_amount_stops_at_the_first_question(amount):
    answer = play(amount=amount)
    assert (answer["result"], states(answer)) == ("unreadable", ["problem"])


def test_an_empty_form_does_not_crash():
    assert play(**dict.fromkeys(GOOD, ""))["result"] == "unreadable"


def test_an_unknown_order_is_explained_with_the_wall():
    answer = play(po_number="PO-9")["steps"][1]["answer"]
    assert answer == "Order PO-9 does not hang on the wall. Same supplier and amount: PO-1."
