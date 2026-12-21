# Tests written by Claude (AI). Idea and direction: Rubaiya.
"""Use the app the way a person does: open pages, send forms, read the answer."""

import csv
import io

# Rubaiya explains: These tests press buttons and read pages, like you would do it. They are
# only much faster, and they never get bored.
HEADER = b"invoice_number,supplier,po_number,amount,currency\n"
ORDERS = b"po_number,supplier,amount,currency\nPO-1,Acme,100.00,EUR\n"


def text(response):
    # Templates wrap long sentences, so compare with single spaces.
    return " ".join(response.get_data(as_text=True).split())


def test_the_sample_day_shows_every_kind_of_exception(browser):
    page = text(browser.post("/uploads/sample/mixed"))
    assert "6 invoices need a person" in page
    for title in (
        "Amount does not match.",
        "Possible duplicate.",
        "No matching order.",
        "Order already billed.",
        "Different currency.",
        "Different supplier.",
    ):
        assert title in page
    assert "25.00 EUR above the order" in page


def test_the_bad_sample_lists_the_rows_it_could_not_read(browser):
    page = text(browser.post("/uploads/sample/broken"))
    assert "<b>5</b> rows not read" in page
    assert "5 rows could not be read" in page
    assert "invoices_with_mistakes.csv, line 3:" in page


def test_upload_review_and_history(browser):
    page = text(browser.upload(HEADER + b"A-1,Acme,PO-1,120.00,EUR\n", ORDERS))
    assert "1 invoice needs a person" in page

    answer = browser.post(
        "/invoices/1/decision", verdict="rejected", reviewer="Mina", comment="Ask for a new one"
    )
    assert answer.status_code == 200
    assert "Rejected by Mina" in text(answer)
    assert "Your decision" not in text(answer)
    assert "Ask for a new one" in text(browser.get("/history"))

    second = browser.post(
        "/invoices/1/decision", verdict="approved", reviewer="Omid", comment="Changed my mind"
    )
    assert second.status_code == 409
    assert "already decided" in text(second)


def test_a_decision_without_a_reason_keeps_what_was_typed(browser):
    browser.upload(HEADER + b"A-1,Acme,PO-1,120.00,EUR\n", ORDERS)
    answer = browser.post("/invoices/1/decision", verdict="approved", reviewer="Mina", comment=" ")
    assert answer.status_code == 400
    assert "short reason" in text(answer)
    assert 'value="Mina"' in text(answer)


def test_missing_and_broken_files_get_a_clear_answer(browser):
    missing = browser.post("/uploads")
    assert (missing.status_code, "choose both files" in text(missing)) == (400, True)
    broken = browser.upload(b"\x00\x01", ORDERS)
    assert (broken.status_code, "not a text file" in text(broken)) == (400, True)


def test_too_much_data_is_refused(browser):
    browser.get("/")
    answer = browser.upload(b"x" * (1024 * 1024 + 1), ORDERS)
    assert answer.status_code == 413
    assert "larger than 1 MB" in text(answer)


def test_text_from_a_file_cannot_become_html(browser):
    page = text(browser.upload(HEADER + b"A-1,<script>alert(1)</script>,PO-1,1.00,EUR\n", ORDERS))
    assert "<script>" not in page
    assert "&lt;script&gt;" in page


def test_a_form_without_the_token_is_refused(browser):
    browser.upload(HEADER + b"A-1,Acme,PO-1,120.00,EUR\n", ORDERS)
    answer = browser.client.post(
        "/invoices/1/decision", data={"verdict": "approved", "reviewer": "X", "comment": "X"}
    )
    assert answer.status_code == 400
    assert "Nothing was saved" in text(answer)
    assert "Needs review" in text(browser.get("/invoices/1"))


def test_the_history_file_is_safe_to_open_in_a_spreadsheet(browser):
    browser.upload(HEADER + b"A-1,Acme,PO-1,1120.00,EUR\n", ORDERS)
    browser.post("/invoices/1/decision", verdict="approved", reviewer="Mina", comment="=1+1")
    rows = list(csv.DictReader(io.StringIO(browser.get("/history.csv").get_data(as_text=True))))
    assert rows[0]["comment"] == "'=1+1"
    assert rows[0]["amount"] == "1120.00"
    assert "above the order" in rows[0]["reasons"]


def test_a_matched_invoice_offers_no_decision(browser):
    browser.upload(HEADER + b"A-1,Acme,PO-1,100.00,EUR\n", ORDERS)
    page = text(browser.get("/invoices/1"))
    assert "Nobody has to decide" in page
    assert "Your decision" not in page


def test_sample_files_can_be_downloaded(browser):
    assert browser.get("/samples/invoices.csv").data.startswith(b"invoice_number")


def test_unknown_pages_are_a_404(browser):
    for path in ("/uploads/9", "/invoices/9", "/samples/secrets.csv", "/nothing"):
        assert browser.get(path).status_code == 404
    assert browser.post("/uploads/sample/nothing").status_code == 404


def test_health(browser):
    assert browser.get("/health").json == {"status": "ok"}
    assert "No decisions yet" in text(browser.get("/history"))


def test_the_open_cases_page_empties_as_decisions_are_made(browser):
    assert "No open cases" in text(browser.get("/waiting"))
    browser.upload(HEADER + b"A-1,Acme,PO-1,120.00,EUR\n", ORDERS)
    assert "20.00 EUR above the order" in text(browser.get("/waiting"))
    browser.post("/invoices/1/decision", verdict="approved", reviewer="Mina", comment="Agreed")
    assert "No open cases" in text(browser.get("/waiting"))


def test_after_a_decision_the_next_open_case_is_one_click_away(browser):
    rows = b"A-1,Acme,PO-1,120.00,EUR\nA-2,Acme,PO-9,5.00,EUR\n"
    browser.upload(HEADER + rows, ORDERS)
    decision = {"verdict": "rejected", "reviewer": "Mina", "comment": "No"}
    assert "Next open case: A-2" in text(browser.post("/invoices/1/decision", **decision))
    assert "last open case" in text(browser.post("/invoices/2/decision", **decision))


def test_the_reviewer_types_the_name_only_once(browser):
    rows = b"A-1,Acme,PO-1,120.00,EUR\nA-2,Acme,PO-9,5.00,EUR\n"
    browser.upload(HEADER + rows, ORDERS)
    browser.post("/invoices/1/decision", verdict="rejected", reviewer="Mina", comment="No")
    assert 'value="Mina"' in text(browser.get("/invoices/2"))


def test_the_waiting_total_keeps_currencies_apart(browser):
    page = text(browser.post("/uploads/sample/mixed"))
    assert "Waiting in total: <b>4,180.15 EUR</b> and <b>900.00 USD</b>" in page


def test_results_can_be_downloaded(browser):
    browser.upload(HEADER + b"A-1,Acme,PO-1,100.00,EUR\nA-2,=Acme,PO-9,5.00,EUR\n", ORDERS)
    answer = browser.get("/uploads/1/results.csv").get_data(as_text=True)
    rows = list(csv.DictReader(io.StringIO(answer)))
    assert [row["status"] for row in rows] == ["waiting", "matched"]
    assert rows[0]["supplier"] == "'=Acme"
    assert browser.get("/uploads/9/results.csv").status_code == 404


def test_another_program_can_read_the_results_as_json(browser):
    browser.upload(HEADER + b"A-1,Acme,,100.10,EUR\nA-2,Acme,PO-1,x,EUR\n", ORDERS)
    answer = browser.get("/api/uploads/1").json
    assert answer["invoices"][0]["amount"] == "100.10"
    assert answer["invoices"][0]["po_number"] is None
    assert answer["invoices"][0]["findings"][0]["code"] == "UNKNOWN_ORDER"
    assert answer["unreadable_rows"][0]["line"] == 3
    missing = browser.get("/api/uploads/9")
    assert (missing.status_code, "no upload 9" in missing.json["error"]) == (404, True)


def test_the_xml_sample_is_checked_like_any_other_invoice(browser):
    page = text(browser.post("/uploads/sample/xml"))
    assert "50.00 EUR above the order: 2,449.90 EUR instead of 2,399.90 EUR" in page
    assert browser.get("/samples/einvoice_ubl.xml").mimetype == "application/xml"


def test_every_answer_tells_the_browser_to_run_no_scripts(browser):
    for path in ("/", "/nothing", "/history.csv"):
        headers = browser.get(path).headers
        assert "default-src 'none'" in headers["Content-Security-Policy"]
        assert headers["X-Content-Type-Options"] == "nosniff"


def test_the_menu_marks_the_page_you_are_on(browser):
    assert '<a href="/history" aria-current="page">' in text(browser.get("/history"))
    assert text(browser.get("/history")).count("aria-current") == 1


def test_results_can_be_filtered_by_status(browser):
    browser.post("/uploads/sample/mixed")
    page = text(browser.get("/uploads/1?status=matched"))
    assert "INV-1002" in page and "INV-1003" not in page
    # The numbers at the top still describe the whole upload.
    assert "6 invoices need a person" in page
    assert "INV-1003" in text(browser.get("/uploads/1?status=nonsense"))


def test_the_overview_tells_the_story_in_numbers(browser):
    assert "No invoices yet" in text(browser.get("/overview"))
    browser.post("/uploads/sample/mixed")
    browser.post("/invoices/3/decision", verdict="rejected", reviewer="Mina", comment="No")
    page = text(browser.get("/overview"))
    assert "9 invoices came in." in page
    assert "sure about 3. A person was asked about 6, and has answered 1 so far." in page
    assert "Possible duplicate: 1" in page
