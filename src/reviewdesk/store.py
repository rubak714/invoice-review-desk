# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Everything that touches SQLite: save an upload, list it, and record decisions."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from importlib.resources import files

from reviewdesk.intake import read_invoices, read_orders
from reviewdesk.money import to_cents
from reviewdesk.rules import SeenInvoice, check_batch

# Rubaiya explains: This file is the cupboard. When you switch the computer off and on again,
# everything is still in it.
VERDICTS = ("approved", "rejected")

# The status is worked out from the findings and the decision every time. It is not a column
# of its own, so it can never disagree with them.
INVOICE_QUERY = """
    SELECT i.*, d.verdict, d.reviewer, d.comment, d.decided_at,
           CASE
               WHEN d.verdict IS NOT NULL THEN d.verdict
               WHEN EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = i.id) THEN 'waiting'
               ELSE 'matched'
           END AS status
    FROM invoices i LEFT JOIN decisions d ON d.invoice_id = i.id
"""


class NotReviewable(Exception):
    """The invoice is not waiting for a decision."""


def connect(path: str) -> sqlite3.Connection:
    """Open the database. Transactions are started by hand, see save_upload."""
    # Open the cupboard. If it does not exist yet, SQLite builds it.
    connection = sqlite3.connect(path, isolation_level=None)
    # Now we can ask for row["supplier"] and not only for "column number four".
    connection.row_factory = sqlite3.Row
    # A decision must belong to a real invoice. SQLite only checks this when we ask.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the tables if this is a new database."""
    connection.executescript(files("reviewdesk").joinpath("schema.sql").read_text("utf-8"))


def save_upload(
    connection: sqlite3.Connection,
    invoice_file: str,
    invoice_data: bytes,
    order_file: str,
    order_data: bytes,
) -> int:
    """Read both files, check them, save everything, and return the number of the upload."""
    # Read first. If a file is useless, we stop here and save nothing.
    invoices, invoice_issues = read_invoices(invoice_data)
    orders, order_issues = read_orders(order_data)

    # Rubaiya explains: Imagine two children who want to write in the same notebook at the same
    # second. Here one writes, the other waits, and then the second one can see what the first one
    # wrote.
    # Lock before reading the history. Otherwise two uploads at the same moment would not see
    # each other, and the same invoice could pass in both.
    connection.execute("BEGIN IMMEDIATE")
    # Everything below is saved together or not at all. No half finished work.
    with connection:
        # Ask the careful friend, and hand over the notebook.
        results = check_batch(invoices, orders, _history(connection))
        # Write down the upload itself: when, and which files.
        batch_id = connection.execute(
            "INSERT INTO batches (created_at, invoice_file, order_file) VALUES (?, ?, ?)",
            (_now(), invoice_file, order_file),
        ).lastrowid
        for result in results:
            # Take one answer apart into the invoice and its order.
            invoice, order = result.invoice, result.order
            invoice_id = connection.execute(
                # The question marks are important. The text goes in as text and can never become
                # a command.
                "INSERT INTO invoices (batch_id, line, number, supplier, po_number, cents,"
                " currency, order_supplier, order_cents, order_currency)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    batch_id,
                    invoice.line,
                    invoice.number,
                    invoice.supplier,
                    invoice.po_number,
                    to_cents(invoice.amount),
                    invoice.currency,
                    order.supplier if order else None,
                    to_cents(order.amount) if order else None,
                    order.currency if order else None,
                ),
            ).lastrowid
            # Save every reason that belongs to this invoice.
            connection.executemany(
                "INSERT INTO findings (invoice_id, code, message) VALUES (?, ?, ?)",
                [(invoice_id, finding.code, finding.message) for finding in result.findings],
            )
        # Save the rows nobody could read, too.
        connection.executemany(
            "INSERT INTO row_issues (batch_id, file, line, message) VALUES (?, ?, ?, ?)",
            [(batch_id, i.file, i.line, i.message) for i in invoice_issues + order_issues],
        )
    return batch_id


# Rubaiya explains: Now a person speaks. The computer wants three things: yes or no, your name,
# and why. Without the why, nobody would understand it next month.
def decide(
    connection: sqlite3.Connection, invoice_id: int, verdict: str, reviewer: str, comment: str
) -> None:
    """Record one decision by one person. A second decision on the same invoice is refused."""
    # Spaces alone are not a name and not a reason.
    reviewer, comment = reviewer.strip(), comment.strip()
    # Only two answers exist. "Maybe" is not one of them.
    if verdict not in VERDICTS:
        raise ValueError("Please choose approve or reject.")
    # No name, no decision.
    if not reviewer:
        raise ValueError("Please write your name, so the history shows who decided.")
    # No reason, no decision.
    if not comment:
        raise ValueError("Please write a short reason, so the next person understands it.")

    # Is there a question to answer at all?
    invoice = get_invoice(connection, invoice_id)
    if invoice is None or invoice["status"] == "matched":
        raise NotReviewable("This invoice has no open question, so there is nothing to decide.")
    try:
        connection.execute(
            # I want a person here. The app sees the paper, but not the phone call.
            "INSERT INTO decisions (invoice_id, verdict, reviewer, comment, decided_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (invoice_id, verdict, reviewer, comment, _now()),
        )
    # The database says: there is a decision already. The first one counts.
    except sqlite3.IntegrityError as error:
        raise NotReviewable("Somebody already decided this invoice.") from error


def list_batches(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """All uploads, newest first, with how many invoices they had and how many still wait."""
    return connection.execute(
        f"""
        SELECT b.*, count(v.id) AS total, coalesce(sum(v.status = 'waiting'), 0) AS waiting
        FROM batches b LEFT JOIN ({INVOICE_QUERY}) v ON v.batch_id = b.id
        GROUP BY b.id ORDER BY b.id DESC
        """
    ).fetchall()


def get_batch(connection: sqlite3.Connection, batch_id: int) -> sqlite3.Row | None:
    """One upload."""
    return connection.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()


def list_invoices(connection: sqlite3.Connection, batch_id: int) -> list[sqlite3.Row]:
    """The invoices of one upload. The ones that wait for a person come first."""
    return connection.execute(
        f"SELECT * FROM ({INVOICE_QUERY}) WHERE batch_id = ? ORDER BY status != 'waiting', line",
        (batch_id,),
    ).fetchall()


def list_waiting(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every open case from every upload, oldest first, so nothing old gets forgotten."""
    return connection.execute(
        f"""
        SELECT v.*, (SELECT group_concat(f.message, ' ') FROM findings f
                     WHERE f.invoice_id = v.id) AS reasons
        FROM ({INVOICE_QUERY}) v WHERE v.status = 'waiting' ORDER BY v.id
        """
    ).fetchall()


def get_invoice(connection: sqlite3.Connection, invoice_id: int) -> sqlite3.Row | None:
    """One invoice with its status and decision."""
    return connection.execute(
        f"SELECT * FROM ({INVOICE_QUERY}) WHERE id = ?", (invoice_id,)
    ).fetchone()


def list_findings(connection: sqlite3.Connection, batch_id: int) -> dict[int, list[sqlite3.Row]]:
    """The findings of one upload, grouped by invoice."""
    # Sort the reasons into small piles, one pile for each invoice.
    grouped: dict[int, list[sqlite3.Row]] = {}
    for row in connection.execute(
        "SELECT f.* FROM findings f JOIN invoices i ON i.id = f.invoice_id"
        " WHERE i.batch_id = ? ORDER BY f.id",
        (batch_id,),
    ):
        grouped.setdefault(row["invoice_id"], []).append(row)
    return grouped


def list_row_issues(connection: sqlite3.Connection, batch_id: int) -> list[sqlite3.Row]:
    """The rows of one upload that could not be read."""
    return connection.execute(
        "SELECT * FROM row_issues WHERE batch_id = ? ORDER BY file, line, id", (batch_id,)
    ).fetchall()


def count_statuses(connection: sqlite3.Connection) -> dict[str, int]:
    """How many invoices ended up where, over all uploads."""
    # Start at zero, so that an empty group still shows up as 0.
    counts = {status: 0 for status in ("matched", "waiting", "approved", "rejected")}
    counts.update(
        connection.execute(
            f"SELECT status, count(*) FROM ({INVOICE_QUERY}) GROUP BY status"
        ).fetchall()
    )
    return counts


def count_reasons(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """How often each check found something, most frequent first."""
    return connection.execute(
        "SELECT code, count(*) AS times FROM findings GROUP BY code ORDER BY times DESC, code"
    ).fetchall()


def list_decisions(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """The audit history, newest first, with the findings the reviewer saw."""
    return connection.execute(
        """
        SELECT d.*, i.batch_id, i.number, i.supplier, i.po_number, i.cents, i.currency,
               (SELECT group_concat(f.message, ' ') FROM findings f WHERE f.invoice_id = i.id)
                   AS reasons
        FROM decisions d JOIN invoices i ON i.id = d.invoice_id
        ORDER BY d.id DESC
        """
    ).fetchall()


def _history(connection: sqlite3.Connection) -> list[SeenInvoice]:
    """Every invoice from earlier uploads, oldest first."""
    return [
        SeenInvoice(
            number=row["number"],
            supplier=row["supplier"],
            po_number=row["po_number"],
            where=f"upload {row['batch_id']}, line {row['line']}",
            rejected=row["status"] == "rejected",
        )
        for row in connection.execute(f"SELECT * FROM ({INVOICE_QUERY}) ORDER BY id")
    ]


# Everybody uses the same clock here, no matter in which country they sit.
def _now() -> str:
    """The current time in UTC, so the history does not jump when the clocks change."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
