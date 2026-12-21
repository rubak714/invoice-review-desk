# Tests written by Claude (AI). Idea and direction: Rubaiya.
"""Two people at the same moment. These tests use real threads and a real database file."""

import threading

from reviewdesk import store

# Rubaiya explains: Eight people run through the same door at the same second. Only one may get
# through. This test lets them run.
ORDERS = b"po_number,supplier,amount,currency\nPO-1,Acme,100.00,EUR\n"
INVOICES = b"invoice_number,supplier,po_number,amount,currency\nA-1,Acme,PO-1,%s,EUR\n"


def together(path, job, count=8):
    """Run the same job in several threads that all wait for one starting signal."""
    start = threading.Barrier(count)
    outcomes = []

    def work(number):
        connection = store.connect(path)
        start.wait()
        try:
            outcomes.append(job(connection, number))
        except store.NotReviewable:
            outcomes.append("refused")
        finally:
            connection.close()

    threads = [threading.Thread(target=work, args=(number,)) for number in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(outcomes) == count
    return outcomes


def test_the_same_invoice_uploaded_eight_times_at_once_passes_only_once(database, tmp_path):
    path = str(tmp_path / "test.sqlite3")
    together(path, lambda c, _: store.save_upload(c, "i", INVOICES % b"100.00", "o", ORDERS))
    rows = [store.list_invoices(database, batch["id"])[0] for batch in store.list_batches(database)]
    assert sorted(row["status"] for row in rows) == ["matched"] + ["waiting"] * 7


def test_eight_people_decide_at_once_and_only_one_decision_counts(database, tmp_path):
    store.save_upload(database, "i", INVOICES % b"120.00", "o", ORDERS)

    def job(connection, number):
        store.decide(connection, 1, "approved", f"Person {number}", "Agreed")
        return "saved"

    outcomes = together(str(tmp_path / "test.sqlite3"), job)
    assert sorted(outcomes) == ["refused"] * 7 + ["saved"]
    assert len(store.list_decisions(database)) == 1
