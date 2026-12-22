# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Read the two files and keep a record of every row that could not be read.

Two kinds of trouble are treated differently on purpose:

* The whole file is unusable (wrong columns, empty, not text): stop with a FileProblem.
* One row is unusable: read the rest, and report that row with its line number.

A row is never dropped in silence. A missing invoice that nobody hears about is worse than
an error message.
"""

from __future__ import annotations

import csv
import io

from reviewdesk.einvoice import looks_like_xml, read_xml_invoice
from reviewdesk.models import MAX_CELL, FileProblem, Invoice, Order, RowIssue, reference_key
from reviewdesk.money import CURRENCIES, parse_amount

# Rubaiya explains: This file is the person at the front door. It opens every letter, reads it
# slowly, and says out loud when it cannot read something.
INVOICE_COLUMNS = ("invoice_number", "supplier", "po_number", "amount", "currency")
# An order needs one column less, because it has no invoice number.
ORDER_COLUMNS = ("po_number", "supplier", "amount", "currency")
# A thousand letters are enough for one visit.
MAX_ROWS = 1000


# Rubaiya explains: Two lists come back: the letters that could be read, and the letters that
# could not. If the second list did not exist, a letter could get lost and nobody would know.
def read_invoices(data: bytes) -> tuple[list[Invoice], list[RowIssue]]:
    """Every readable invoice, plus an issue for every row that was not readable."""
    # Boxes inside boxes? Then the other reader does the work.
    if looks_like_xml(data):
        return [read_xml_invoice(data)], []
    # Two empty trays: one for good rows, one for rows with trouble.
    invoices, issues = [], []
    # Take the rows one by one, like letters from a pile.
    for line, cells, problem in _rows(data, INVOICE_COLUMNS, "invoice file"):
        try:
            # The row already looked broken from the outside.
            if problem:
                raise ValueError(problem)
            # Every cell goes through its own check. If one says no, we land at "except" below.
            invoices.append(
                Invoice(
                    line=line,
                    number=_reference(cells, "invoice_number"),
                    supplier=_text(cells, "supplier"),
                    # The order number may be empty. That is not unreadable, only strange, so a
                    # person will see it.
                    po_number=cells["po_number"],
                    amount=parse_amount(_text(cells, "amount")),
                    currency=_currency(cells),
                )
            )
        # Do not throw the letter away. Write down the line and the reason.
        except ValueError as error:
            issues.append(RowIssue("invoices", line, str(error)))
    return invoices, issues


def read_orders(data: bytes) -> tuple[dict[str, Order], list[RowIssue]]:
    """Orders by their reference key, plus an issue for every row that was not usable."""
    # A dict is like a phone book: you give it an order number and it finds the order.
    orders: dict[str, Order] = {}
    issues = []
    # First collect everything, because the same order could come twice.
    repeated: dict[str, list[Order]] = {}
    # The same careful reading as for the invoices.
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
        # One bad row is noted, and then we go on with the next one.
        except ValueError as error:
            issues.append(RowIssue("orders", line, str(error)))
            continue
        # Put the order on the small pile that belongs to its number.
        repeated.setdefault(reference_key(order.po_number), []).append(order)

    # The same order number twice means nobody can say which row is right. Using neither sends
    # its invoices to a person, and that is safer than picking one.
    for key, rows in repeated.items():
        # Only one on the pile: good, this order can be used.
        if len(rows) == 1:
            orders[key] = rows[0]
            continue
        # More than one: note every row, so that a person can repair the file.
        for order in rows:
            issues.append(
                RowIssue(
                    "orders",
                    order.line,
                    f"order {order.po_number} is listed {len(rows)} times, so no row was used",
                )
            )
    # Give the trouble back in the order of the lines. That is easier to follow.
    return orders, sorted(issues, key=lambda issue: issue.line)


def _rows(data: bytes, columns: tuple[str, ...], label: str):
    """Yield (line number, cells, problem) for each row. Problem is None when the shape is fine."""
    # First turn the raw bytes into letters.
    text = _decode(data, label)
    # The top line has the names of the columns.
    first_line = text.split("\n", 1)[0]
    # Rubaiya explains: CSV is a table made of plain text. Something has to stand between the cells.
    # Some people use a comma, some a semicolon, so we look which one is there more often.
    # German Excel saves CSV with semicolons, because the comma is already used for cents.
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        # Clean the names: "PO Number" and "po_number" should be the same.
        header = [cell.strip().casefold().replace(" ", "_") for cell in next(reader, [])]
        # Which columns do we need but cannot find?
        missing = [column for column in columns if column not in header]
        if missing:
            raise FileProblem(f"The {label} has no column named {', '.join(missing)}.")
        # Two columns with the same name? Then we do not know which one to believe.
        if len(set(header)) != len(header):
            raise FileProblem(f"The {label} has two columns with the same name.")

        # Count the rows.
        found = 0
        for row in reader:
            # An empty line is not a mistake. Just step over it.
            if not any(cell.strip() for cell in row):
                continue
            found += 1
            # Too many. Better to say it than to work half of them.
            if found > MAX_ROWS:
                raise FileProblem(f"The {label} has more than {MAX_ROWS} rows. Please split it.")
            # A row with the wrong number of cells is often 1,234.56 without quotes. Reading it
            # anyway would shift the cells and could turn it into an amount of 1.
            # At first we believe the row is fine.
            problem = None
            if len(row) != len(header):
                problem = f"expected {len(header)} cells but found {len(row)}"
            # Put name and cell together: "amount" belongs to "120.00".
            cells = dict(zip(header, (cell.strip() for cell in row), strict=False))
            if problem is None and any(len(cell) > MAX_CELL for cell in cells.values()):
                problem = f"a cell is longer than {MAX_CELL} characters"
            # Hand over one row and wait until somebody asks for the next one.
            yield reader.line_num, cells, problem
    # The table itself is broken, for example a quote that never ends.
    except csv.Error as error:
        raise FileProblem(
            f"The {label} is not a valid CSV file (line {reader.line_num}: {error})."
        ) from error
    # Only names and no rows: there is nothing to check.
    if found == 0:
        raise FileProblem(f"The {label} has a header but no rows.")


def _decode(data: bytes, label: str) -> str:
    """UTF-8 first, then the encoding older Excel versions use on Windows."""
    # Nothing inside at all.
    if not data.strip():
        raise FileProblem(f"The {label} is empty.")
    # This sign never appears in normal text. The file is probably a picture or a real Excel file.
    if b"\x00" in data:
        raise FileProblem(f"The {label} is not a text file. Please save it as CSV first.")
    # Try the modern alphabet first, then the old Windows one.
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            # That alphabet did not fit. Try the next.
            continue
    raise FileProblem(f"The {label} uses a text encoding this tool cannot read.")


def _text(cells: dict[str, str], column: str) -> str:
    """A cell that must not be empty."""
    # Empty where something must be.
    if not cells[column]:
        raise ValueError(f"{column} is empty")
    return cells[column]


def _reference(cells: dict[str, str], column: str) -> str:
    """A cell that must hold at least one letter or digit, so it can be compared."""
    # First make sure there is something at all.
    value = _text(cells, column)
    # "---" is not empty, but nobody can look it up.
    if not reference_key(value):
        raise ValueError(f'{column} "{value}" has no letters or digits')
    return value


def _currency(cells: dict[str, str]) -> str:
    """One of the supported currency codes."""
    # "eur" and "EUR" are the same money.
    code = _text(cells, "currency").upper()
    # Other money, for example yen, has no cents. So we do not pretend to understand it.
    if code not in CURRENCIES:
        raise ValueError(f'currency "{code}" is not one of {", ".join(CURRENCIES)}')
    return code
