# Code written by Claude (AI). Idea and direction: Rubaiya.
"""The Flask pages. They collect input and show results. The decisions live in other files."""

from __future__ import annotations

import csv
import io
import os
import secrets
from importlib.resources import files

from flask import (
    Flask,
    Response,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from reviewdesk import store
from reviewdesk.intake import INVOICE_COLUMNS, ORDER_COLUMNS
from reviewdesk.models import FileProblem
from reviewdesk.money import from_cents, show
from reviewdesk.rules import TITLES

# Rubaiya explains: This file is the waiter. It brings your order to the kitchen and brings the
# plate back to you. It does not cook. All the thinking happens in the other files.
SAMPLES = {
    "mixed": ("invoices.csv", "purchase_orders.csv"),
    "xml": ("einvoice_ubl.xml", "purchase_orders.csv"),
    "broken": ("invoices_with_mistakes.csv", "purchase_orders.csv"),
}
# Only these files can be downloaded. Everything else on the computer stays closed.
SAMPLE_FILES = {name for pair in SAMPLES.values() for name in pair}


def create_app(database: str | None = None) -> Flask:
    """Build the app. Tests pass their own database, so they never touch real decisions."""
    # Hire the waiter.
    app = Flask(__name__)
    # Tell the waiter the rules of the house.
    app.config.update(
        DATABASE=database or os.environ.get("REVIEW_DESK_DB", "review_desk.sqlite3"),
        # A random key signs the form tokens. Set the variable to keep it across restarts.
        SECRET_KEY=os.environ.get("REVIEW_DESK_SECRET") or secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Lax",
        # One megabyte is the biggest parcel we accept.
        MAX_CONTENT_LENGTH=1024 * 1024,
    )
    # Open the cupboard once, to make sure the shelves are there.
    connection = store.connect(app.config["DATABASE"])
    store.create_tables(connection)
    connection.close()

    # After every visit: close the cupboard.
    app.teardown_appcontext(_close_database)
    # Before every visit: look for the secret sticker.
    app.before_request(_check_form_token)
    # Before the answer leaves: add the safety rules.
    app.after_request(_add_security_headers)
    # Small helpers for the pages.
    app.jinja_env.globals.update(form_token=_form_token, titles=TITLES)
    app.jinja_env.filters["money"] = lambda cents, currency: show(from_cents(cents), currency)

    # The menu. On the left the address, on the right the function that answers. "get" only looks,
    # "post" changes something.
    app.get("/")(home)
    app.post("/uploads")(upload)
    app.post("/uploads/sample/<name>")(upload_sample)
    app.get("/uploads/<int:batch_id>")(show_batch)
    app.get("/uploads/<int:batch_id>/results.csv")(batch_csv)
    app.get("/invoices/<int:invoice_id>")(show_invoice)
    app.post("/invoices/<int:invoice_id>/decision")(record_decision)
    app.get("/overview")(overview)
    app.get("/waiting")(waiting)
    app.get("/history")(history)
    app.get("/history.csv")(history_csv)
    app.get("/samples/<name>")(sample_file)
    app.get("/api/uploads/<int:batch_id>")(batch_json)
    app.get("/health")(health)
    # When something goes wrong, show a friendly page.
    app.register_error_handler(400, _expired_form)
    app.register_error_handler(404, _not_found)
    app.register_error_handler(413, _too_large)
    return app


def home(problem: str | None = None, status: int = 200):
    """The start page: upload two files, or try the sample data."""
    page = render_template(
        "home.html",
        batches=store.list_batches(_database()),
        problem=problem,
        invoice_columns=INVOICE_COLUMNS,
        order_columns=ORDER_COLUMNS,
    )
    return page, status


# Rubaiya explains: Two files, please. One alone is not enough, because you cannot compare a
# thing with nothing.
def upload():
    """Check two uploaded files and go to the results."""
    # Take both files out of the parcel.
    invoices, orders = request.files.get("invoices"), request.files.get("orders")
    if not (invoices and invoices.filename and orders and orders.filename):
        return home("Please choose both files: the invoices and the purchase orders.", 400)
    return _save(invoices.filename, invoices.read(), orders.filename, orders.read())


def upload_sample(name: str):
    """The same path as a real upload, with the synthetic files from this repository."""
    # We only know our own samples.
    if name not in SAMPLES:
        abort(404)
    invoices, orders = SAMPLES[name]
    return _save(invoices, _read_sample(invoices), orders, _read_sample(orders))


def show_batch(batch_id: int):
    """The results of one upload."""
    # Find the upload. If it does not exist, say so.
    batch = store.get_batch(_database(), batch_id)
    if batch is None:
        abort(404)
    invoices = store.list_invoices(_database(), batch_id)
    # Four small counters, all at zero.
    counts = {status: 0 for status in ("waiting", "matched", "approved", "rejected")}
    open_cents: dict[str, int] = {}
    for invoice in invoices:
        counts[invoice["status"]] += 1
        if invoice["status"] == "waiting":
            # One sum per currency. Adding euros and dollars would give a number of nothing.
            currency = invoice["currency"]
            open_cents[currency] = open_cents.get(currency, 0) + invoice["cents"]
    # Did you click on one of the numbers? Then show only that group.
    only = request.args.get("status", "")
    if only not in counts:
        only = ""
    return render_template(
        "batch.html",
        batch=batch,
        only=only,
        invoices=[row for row in invoices if not only or row["status"] == only],
        counts=counts,
        open_cents=open_cents,
        findings=store.list_findings(_database(), batch_id),
        issues=store.list_row_issues(_database(), batch_id),
    )


def batch_csv(batch_id: int):
    """The results of one upload, for whoever continues the work in a spreadsheet."""
    if store.get_batch(_database(), batch_id) is None:
        abort(404)
    # Get all reasons at once and not one by one. That is faster.
    findings = store.list_findings(_database(), batch_id)
    rows = [
        [row["status"], row["number"], row["supplier"], row["po_number"]]
        + [f"{from_cents(row['cents']):.2f}", row["currency"]]
        + [" ".join(finding["message"] for finding in findings.get(row["id"], []))]
        for row in store.list_invoices(_database(), batch_id)
    ]
    header = ["status", "invoice_number", "supplier", "po_number", "amount", "currency", "reasons"]
    return _csv_download(f"upload-{batch_id}-results.csv", header, rows)


def batch_json(batch_id: int):
    """The same results for another program. Amounts are text, because JSON numbers are floats."""
    batch = store.get_batch(_database(), batch_id)
    if batch is None:
        return {"error": f"There is no upload {batch_id}."}, 404
    findings = store.list_findings(_database(), batch_id)
    return {
        "upload": batch_id,
        "created_at": batch["created_at"],
        "invoices": [
            {
                "invoice_number": row["number"],
                "supplier": row["supplier"],
                # null says clearly "there is none". An empty text could be an accident.
                "po_number": row["po_number"] or None,
                "amount": f"{from_cents(row['cents']):.2f}",
                "currency": row["currency"],
                "status": row["status"],
                "findings": [
                    {"code": finding["code"], "message": finding["message"]}
                    for finding in findings.get(row["id"], [])
                ],
            }
            for row in store.list_invoices(_database(), batch_id)
        ],
        "unreadable_rows": [
            {"file": issue["file"], "line": issue["line"], "message": issue["message"]}
            for issue in store.list_row_issues(_database(), batch_id)
        ],
    }


def show_invoice(invoice_id: int, problem: str | None = None, status: int = 200):
    """One invoice next to its order, with the reasons and the decision form."""
    # Find the invoice.
    invoice = store.get_invoice(_database(), invoice_id)
    if invoice is None:
        abort(404)
    findings = store.list_findings(_database(), invoice["batch_id"]).get(invoice_id, [])
    page = render_template(
        "invoice.html",
        invoice=invoice,
        findings=findings,
        codes={finding["code"] for finding in findings},
        # The next letter that waits, so that you can go on without searching.
        next_case=next(
            (row for row in store.list_waiting(_database()) if row["id"] != invoice_id), None
        ),
        problem=problem,
    )
    return page, status


def record_decision(invoice_id: int):
    """Save approve or reject, with a name and a reason."""
    form = request.form
    try:
        # Hand the answer to the cupboard. It checks the rules itself.
        store.decide(
            _database(),
            invoice_id,
            form.get("verdict", ""),
            form.get("reviewer", ""),
            form.get("comment", ""),
        )
    # Something is missing in the form. Show it again and keep what was typed.
    except ValueError as error:
        return show_invoice(invoice_id, str(error), 400)
    # Too late, somebody else was faster.
    except store.NotReviewable as error:
        return show_invoice(invoice_id, str(error), 409)
    # Remember the name, so that you type it only once.
    session["reviewer"] = form["reviewer"].strip()
    return redirect(url_for("show_invoice", invoice_id=invoice_id))


def overview():
    """The whole desk in two small charts."""
    counts = store.count_statuses(_database())
    # Swap the short code names for words that people understand.
    reasons = [(TITLES[row["code"]], row["times"]) for row in store.count_reasons(_database())]
    return render_template(
        "overview.html", counts=counts, total=sum(counts.values()), reasons=reasons
    )


def waiting():
    """Everything that still needs a person."""
    return render_template("waiting.html", invoices=store.list_waiting(_database()))


def history():
    """Who decided what, when and why."""
    return render_template("history.html", decisions=store.list_decisions(_database()))


def history_csv():
    """The same history as a file for a spreadsheet."""
    header = ["decided_at", "verdict", "reviewer", "comment", "invoice_number", "supplier"]
    header += ["po_number", "amount", "currency", "reasons"]
    rows = [
        [row["decided_at"], row["verdict"], row["reviewer"], row["comment"], row["number"]]
        + [row["supplier"], row["po_number"], f"{from_cents(row['cents']):.2f}"]
        + [row["currency"], row["reasons"]]
        for row in store.list_decisions(_database())
    ]
    return _csv_download("review-history.csv", header, rows)


def sample_file(name: str):
    """Download a sample file, to look inside or to change it and upload it again."""
    if name not in SAMPLE_FILES:
        abort(404)
    return Response(
        _read_sample(name),
        mimetype="application/xml" if name.endswith(".xml") else "text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


def health():
    """A small answer for a monitoring check. It also proves that the database opens."""
    # Ask the cupboard one tiny question. If it answers, all is well.
    _database().execute("SELECT 1 FROM batches LIMIT 1")
    return {"status": "ok"}


def _save(invoice_name: str, invoice_data: bytes, order_name: str, order_data: bytes):
    """Shared by both upload routes. A bad file goes back to the start page with a reason."""
    try:
        # Read, check and save, in one go.
        batch_id = store.save_upload(
            _database(), invoice_name, invoice_data, order_name, order_data
        )
    # The file was no good. Go back to the start and say why.
    except FileProblem as error:
        return home(str(error), 400)
    # Redirect, so that refreshing the page does not upload the files a second time.
    return redirect(url_for("show_batch", batch_id=batch_id))


def _csv_download(name: str, header: list[str], rows: list[list[str]]) -> Response:
    """A CSV file for a spreadsheet, with every cell made safe."""
    # A sheet of paper that exists only in the memory.
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([_spreadsheet_safe(cell) for cell in row] for row in rows)
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


def _read_sample(name: str) -> bytes:
    return files("reviewdesk").joinpath("sample_data", name).read_bytes()


# Rubaiya explains: A cell can hide a command that starts with "=". We put a small mark in front
# of it, and the command becomes just a word.
def _spreadsheet_safe(text: str) -> str:
    """A cell that starts with = or + can run as a formula in Excel. A quote in front stops it."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _database():
    """One database connection per request."""
    # Open it only once for each visit.
    if "database" not in g:
        g.database = store.connect(current_app.config["DATABASE"])
    return g.database


def _close_database(_error=None) -> None:
    # Take it out, and close it if it was open.
    connection = g.pop("database", None)
    if connection is not None:
        connection.close()


def _form_token() -> str:
    """A secret per browser session that every form sends back."""
    # A new visitor gets a new sticker.
    if "form_token" not in session:
        session["form_token"] = secrets.token_hex(16)
    return session["form_token"]


# Rubaiya explains: Every form gets a secret sticker. When it comes back without the sticker, it
# was not our form, and we do not open it.
def _check_form_token() -> None:
    """Refuse a POST from another website, so nobody can approve through a hidden form."""
    # Only looking is always allowed. Changing something needs the sticker.
    if request.method == "POST":
        expected = session.get("form_token", "")
        if not expected or not secrets.compare_digest(
            expected.encode(), request.form.get("form_token", "").encode()
        ):
            abort(400)


def _add_security_headers(response: Response) -> Response:
    """Tell the browser to load nothing from elsewhere and to run no scripts at all."""
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; img-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    )
    # And please do not guess what kind of file this is.
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def _expired_form(_error):
    text = "Nothing was saved. Please go back, reload the page and try again."
    return render_template("message.html", title="This form has expired", text=text), 400


def _not_found(_error):
    return render_template(
        "message.html", title="Nothing here", text="This page does not exist."
    ), 404


def _too_large(_error):
    text = "The files are larger than 1 MB together. Please split them."
    return render_template("message.html", title="Files too large", text=text), 413
