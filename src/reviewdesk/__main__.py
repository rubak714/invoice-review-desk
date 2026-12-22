# Code written by Claude (AI). Idea and direction: Rubaiya.
"""The review-desk command: start the app, or check two files without the browser."""

from __future__ import annotations

import argparse
import tempfile
from collections.abc import Sequence
from pathlib import Path

from reviewdesk.intake import read_invoices, read_orders
from reviewdesk.models import FileProblem
from reviewdesk.money import show
from reviewdesk.rules import TITLES, check_batch
from reviewdesk.web import create_app


# Rubaiya explains: This is the light switch. You type review-desk, and the desk opens.
def main(arguments: Sequence[str] | None = None) -> int:
    """Read the options and do one of the two jobs."""
    # This part reads what you typed after the name of the command.
    parser = argparse.ArgumentParser(prog="review-desk", description="Start Invoice Review Desk.")
    # The port is like the number of a door in your computer.
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", help="database file (default: review_desk.sqlite3 in this folder)")
    parser.add_argument(
        "--demo", action="store_true", help="use an empty desk that is thrown away at the end"
    )
    commands = parser.add_subparsers(dest="command")
    # A second job: only check, without opening the website.
    check = commands.add_parser("check", help="check two files in the terminal, save nothing")
    check.add_argument("invoices", type=Path)
    check.add_argument("orders", type=Path)
    options = parser.parse_args(arguments)

    # You asked only for a check.
    if options.command == "check":
        return check_files(options.invoices, options.orders)
    # A desk made of paper: use it, then throw it away.
    if options.demo:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            serve(str(Path(folder) / "demo.sqlite3"), options.port)
    else:
        serve(options.db, options.port)
    return 0


def serve(database: str | None, port: int) -> None:
    """Run the app until somebody presses Ctrl+C."""
    # 127.0.0.1 means only this computer can open it. There is no login, so that matters.
    create_app(database).run(host="127.0.0.1", port=port)


def check_files(invoice_file: Path, order_file: Path) -> int:
    """Print the results. Returns 0 if all is fine, 1 if a person is needed, 2 for a bad file.

    The numbers let a script react, for example to send a message only when there is work.
    """
    try:
        # The same readers as in the app.
        invoices, invoice_issues = read_invoices(invoice_file.read_bytes())
        orders, order_issues = read_orders(order_file.read_bytes())
    # The file is missing or useless.
    except (FileProblem, OSError) as error:
        print(f"Cannot check: {error}")
        return 2

    # The same rules as in the app.
    results = check_batch(invoices, orders)
    # Keep only the ones where something was found.
    waiting = [result for result in results if result.findings]
    # Print each one with its reasons.
    for result in waiting:
        invoice = result.invoice
        print(f"{invoice.number}  {invoice.supplier}  {show(invoice.amount, invoice.currency)}")
        for finding in result.findings:
            print(f"    {TITLES[finding.code]}. {finding.message}")
    # And the rows that could not be read.
    issues = invoice_issues + order_issues
    for issue in issues:
        print(f"{issue.file} line {issue.line} could not be read: {issue.message}")
    print(
        f"{len(results) - len(waiting)} matched, {len(waiting)} need a person, "
        f"{len(issues)} rows not read"
    )
    # 1 is like a raised hand: please, somebody look at this.
    return 1 if waiting or issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
