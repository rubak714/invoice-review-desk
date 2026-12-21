# Tests written by Claude (AI). Idea and direction: Rubaiya.
import sqlite3

import pytest

from reviewdesk import store
from reviewdesk.models import FileProblem

ORDERS = b"po_number,supplier,amount,currency\nPO-1,Acme,100.10,EUR\n"
INVOICES = b"invoice_number,supplier,po_number,amount,currency\nA-1,Acme,PO-1,%s,EUR\n"


def save(database, amount=b"100.10"):
    batch = store.save_upload(database, "i.csv", INVOICES % amount, "o.csv", ORDERS)
    return store.list_invoices(database, batch)[0]


def test_a_match_is_saved_with_exact_money(database):
    row = save(database)
    assert (row["status"], row["cents"], row["order_cents"]) == ("matched", 10010, 10010)


def test_the_same_file_twice_is_flagged(database):
    save(database)
    again = save(database)
    assert again["status"] == "waiting"
    finding = store.list_findings(database, again["batch_id"])[again["id"]][0]
    assert "upload 1, line 2" in finding["message"]


def test_a_refused_file_saves_nothing(database):
    with pytest.raises(FileProblem):
        store.save_upload(database, "i.csv", INVOICES % b"1.00", "o.csv", b"")
    assert store.list_batches(database) == []


def test_a_decision_is_saved_once_and_only_once(database):
    row = save(database, b"200.00")
    store.decide(database, row["id"], "approved", " Mina ", " Agreed by phone ")
    saved = store.get_invoice(database, row["id"])
    assert (saved["status"], saved["reviewer"], saved["comment"]) == (
        "approved",
        "Mina",
        "Agreed by phone",
    )
    with pytest.raises(store.NotReviewable, match="already"):
        store.decide(database, row["id"], "rejected", "Omid", "Too late")
    assert len(store.list_decisions(database)) == 1


def test_matched_and_missing_invoices_cannot_be_decided(database):
    for invoice_id in (save(database)["id"], 999):
        with pytest.raises(store.NotReviewable):
            store.decide(database, invoice_id, "approved", "Mina", "Why not")


@pytest.mark.parametrize(
    ("verdict", "reviewer", "comment"),
    [("paid", "Mina", "ok"), ("approved", "  ", "ok"), ("approved", "Mina", "  ")],
)
def test_a_decision_needs_a_verdict_a_name_and_a_reason(database, verdict, reviewer, comment):
    row = save(database, b"200.00")
    with pytest.raises(ValueError):
        store.decide(database, row["id"], verdict, reviewer, comment)
    assert store.get_invoice(database, row["id"])["status"] == "waiting"


@pytest.mark.parametrize(
    "statement", ["UPDATE decisions SET verdict = 'rejected'", "DELETE FROM decisions"]
)
def test_the_database_refuses_to_change_history(database, statement):
    row = save(database, b"200.00")
    store.decide(database, row["id"], "approved", "Mina", "Agreed")
    with pytest.raises(sqlite3.IntegrityError, match="cannot be"):
        database.execute(statement)


def test_upload_list_counts_open_work(database):
    row = save(database, b"200.00")
    assert store.list_batches(database)[0]["waiting"] == 1
    store.decide(database, row["id"], "rejected", "Mina", "Wrong amount")
    batch = store.list_batches(database)[0]
    assert (batch["total"], batch["waiting"]) == (1, 0)


def test_open_cases_from_all_uploads_oldest_first(database):
    first = save(database, b"200.00")
    second = save(database, b"200.00")
    assert [row["id"] for row in store.list_waiting(database)] == [first["id"], second["id"]]
    store.decide(database, first["id"], "rejected", "Mina", "Wrong amount")
    assert [row["id"] for row in store.list_waiting(database)] == [second["id"]]


def test_the_counts_for_the_overview(database):
    row = save(database, b"200.00")
    save(database)
    store.decide(database, row["id"], "rejected", "Mina", "Wrong amount")
    save(database, b"100.10")
    assert store.count_statuses(database) == {
        "matched": 0,
        "waiting": 2,
        "approved": 0,
        "rejected": 1,
    }
    assert [tuple(reason) for reason in store.count_reasons(database)] == [
        ("DUPLICATE_INVOICE", 2),
        ("AMOUNT_MISMATCH", 1),
    ]
