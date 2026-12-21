# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Read the two CSV files and keep a record of every row that could not be read.

Two kinds of trouble are treated differently on purpose:

* The whole file is unusable (wrong columns, empty, not text): stop with a FileProblem.
* One row is unusable: read the rest, and report that row with its line number.

A row is never dropped in silence. A missing invoice that nobody hears about is worse than
an error message.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import Decimal

from reviewdesk.money import CURRENCIES, parse_amount

INVOICE_COLUMNS = ("invoice_number", "supplier", "po_number", "amount", "currency")
ORDER_COLUMNS = ("po_number", "supplier", "amount", "currency")
MAX_ROWS = 1000
MAX_CELL = 120


class FileProblem(ValueError):
    """The file as a whole cannot be used. The message is written for the person uploading."""


@dataclass(frozen=True)
class Invoice:
    """One readable row of the invoice file."""

    line: int
    number: str
    supplier: str
    po_number: str  # may be empty: the rules flag that, because a person has to find the order
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Order:
    """One readable row of the purchase order file."""

    line: int
    po_number: str
    supplier: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class RowIssue:
    """A row that could not be read, and the reason."""

    file: str
    line: int
    message: str


def reference_key(text: str) -> str:
    """Compare numbers the way a person does: "INV-1001", "inv 1001" and "INV1001" are equal."""
    return "".join(char for char in text.casefold() if char.isalnum())


def name_key(text: str) -> str:
    """Compare supplier names without caring about capital letters or extra spaces."""
    return " ".join(text.casefold().split())


def read_invoices(data: bytes) -> tuple[list[Invoice], list[RowIssue]]:
    """Every readable invoice, plus an issue for every row that was not readable."""
    invoices, issues = [], []
    for line, cells, problem in _rows(data, INVOICE_COLUMNS, "invoice file"):
        try:
            if problem:
                raise ValueError(problem)
            invoices.append(
                Invoice(
                    line=line,
                    number=_reference(cells, "invoice_number"),
                    supplier=_text(cells, "supplier"),
                    po_number=cells["po_number"],
                    amount=parse_amount(_text(cells, "amount")),
                    currency=_currency(cells),
                )
            )
        except ValueError as error:
            issues.append(RowIssue("invoices", line, str(error)))
    return invoices, issues


def read_orders(data: bytes) -> tuple[dict[str, Order], list[RowIssue]]:
    """Orders by their reference key, plus an issue for every row that was not usable."""
    orders: dict[str, Order] = {}
    issues = []
    repeated: dict[str, list[Order]] = {}
    for line, cells, problem in _rows(data, ORDER_COLUMNS, "purchase order file"):
        try:
            if problem:
                raise ValueError(problem)
            order = Order(
                line=line,
                po_number=_reference(cells, "po_number"),
                supplier=_text(cells, "supplier"),
                amount=parse_amount(_text(cells, "amount")),
                currency=_currency(cells),
            )
        except ValueError as error:
            issues.append(RowIssue("orders", line, str(error)))
            continue
        repeated.setdefault(reference_key(order.po_number), []).append(order)

    # The same order number twice means nobody can say which row is right. Using neither sends
    # its invoices to a person, and that is safer than picking one.
    for key, rows in repeated.items():
        if len(rows) == 1:
            orders[key] = rows[0]
            continue
        for order in rows:
            issues.append(
                RowIssue(
                    "orders",
                    order.line,
                    f"order {order.po_number} is listed {len(rows)} times, so no row was used",
                )
            )
    return orders, sorted(issues, key=lambda issue: issue.line)


def _rows(data: bytes, columns: tuple[str, ...], label: str):
    """Yield (line number, cells, problem) for each row. Problem is None when the shape is fine."""
    text = _decode(data, label)
    first_line = text.split("\n", 1)[0]
    # German Excel saves CSV with semicolons, because the comma is already used for cents.
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        header = [cell.strip().casefold().replace(" ", "_") for cell in next(reader, [])]
        missing = [column for column in columns if column not in header]
        if missing:
            raise FileProblem(f"The {label} has no column named {', '.join(missing)}.")
        if len(set(header)) != len(header):
            raise FileProblem(f"The {label} has two columns with the same name.")

        found = 0
        for row in reader:
            if not any(cell.strip() for cell in row):
                continue
            found += 1
            if found > MAX_ROWS:
                raise FileProblem(f"The {label} has more than {MAX_ROWS} rows. Please split it.")
            # A row with the wrong number of cells is often 1,234.56 without quotes. Reading it
            # anyway would shift the cells and could turn it into an amount of 1.
            problem = None
            if len(row) != len(header):
                problem = f"expected {len(header)} cells but found {len(row)}"
            cells = dict(zip(header, (cell.strip() for cell in row), strict=False))
            if problem is None and any(len(cell) > MAX_CELL for cell in cells.values()):
                problem = f"a cell is longer than {MAX_CELL} characters"
            yield reader.line_num, cells, problem
    except csv.Error as error:
        raise FileProblem(
            f"The {label} is not a valid CSV file (line {reader.line_num}: {error})."
        ) from error
    if found == 0:
        raise FileProblem(f"The {label} has a header but no rows.")


def _decode(data: bytes, label: str) -> str:
    """UTF-8 first, then the encoding older Excel versions use on Windows."""
    if not data.strip():
        raise FileProblem(f"The {label} is empty.")
    if b"\x00" in data:
        raise FileProblem(f"The {label} is not a text file. Please save it as CSV first.")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileProblem(f"The {label} uses a text encoding this tool cannot read.")


def _text(cells: dict[str, str], column: str) -> str:
    """A cell that must not be empty."""
    if not cells[column]:
        raise ValueError(f"{column} is empty")
    return cells[column]


def _reference(cells: dict[str, str], column: str) -> str:
    """A cell that must hold at least one letter or digit, so it can be compared."""
    value = _text(cells, column)
    if not reference_key(value):
        raise ValueError(f'{column} "{value}" has no letters or digits')
    return value


def _currency(cells: dict[str, str]) -> str:
    """One of the supported currency codes."""
    code = _text(cells, "currency").upper()
    if code not in CURRENCIES:
        raise ValueError(f'currency "{code}" is not one of {", ".join(CURRENCIES)}')
    return code
