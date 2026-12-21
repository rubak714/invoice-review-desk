<div align="center">

<img src="docs/assets/logo.svg" alt="Invoice Review Desk" width="600">

**A small Python and Flask workflow that checks invoices against purchase orders and sends
the odd ones to a person, with the reason.**

[![CI](https://github.com/rubak714/invoice-review-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/rubak714/invoice-review-desk/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20to%203.13-1b2f4b?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/flask-3.1-1b2f4b?logo=flask&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-17653f)](LICENSE)

[See it](#-see-it) ·
[Quick start](#-quick-start) ·
[What it checks](#-what-it-checks) ·
[How it was tested](#-how-it-was-tested) ·
[Who built this](#%EF%B8%8F-how-this-was-built-honestly) ·
[How it works](docs/how-it-works.md)

</div>

---

## 👋 Hi, I am Rubaiya

Imagine an invoice for 1,275 EUR. The order said 1,250 EUR. Is it a mistake, or did somebody
agree to pay for delivery on the phone?

A computer can find the 25 EUR in a millisecond. It cannot know about the phone call. So this
project splits the work: **the tool finds and explains the difference, and a person decides.**
It never pays anything.

It is workflow automation with clear rules. It is not artificial intelligence, and I will not
call it that to sound modern. All companies and amounts in here are invented.

---

## 👀 See it

**The results page.** Open cases come first, and each one says what was compared.

<img src="docs/assets/results.png" alt="Results for nine sample invoices: six need review, each with a written reason, and three matched" width="100%">

**One invoice, next to its order.** The line that differs is marked. Approve or reject needs a
name and a reason.

<img src="docs/assets/invoice-open.png" alt="Invoice INV-1003 over 1,275.00 EUR beside its order over 1,250.00 EUR, with the decision form below" width="100%">

<details>
<summary><b>The decision history, and a file full of mistakes</b></summary>
<br>
<img src="docs/assets/history.png" alt="History table with one approved and one rejected invoice, each with reviewer, reason and what was flagged" width="100%">
<br><br>
<img src="docs/assets/bad-file.png" alt="Five rows that could not be read, each with its line number and the reason, and one row that matched" width="100%">
</details>

---

## 🚀 Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/rubak714/invoice-review-desk.git
cd invoice-review-desk
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -e .
review-desk
```

Open http://127.0.0.1:8080 and press **A normal day**. Nine sample invoices are checked, and six
of them need you. Then press it a second time and see what the duplicate check thinks of that.

To start again with an empty desk, stop the app and delete `review_desk.sqlite3`.

---

## 🧭 The way of one invoice

<img src="docs/assets/workflow.svg" alt="Files are read, checked, and either matched or sent to a person, whose decision goes into a history that cannot be edited" width="100%">

---

## 🔍 What it checks

| Check | Example from the sample data |
|---|---|
| **Amount does not match** | 1,275.00 EUR on the invoice, 1,250.00 EUR on the order |
| **Possible duplicate** | `INV-1001` and later `inv 1001` from the same supplier |
| **No matching order** | The invoice names PO-2999, and nobody ever ordered that |
| **Order already billed** | A second invoice with a new number for the same order |
| **Different currency** | 900.00 USD for an order of 900.00 EUR |
| **Different supplier** | Tannen**burg** Tools instead of Tannen**berg** Tools |

### Three details worth a look

- **It does not guess amounts.** `1.234,56` and `1,234.56` both work. But `1.234` is a thousand
  in Germany and one and a bit in England, so the tool asks for the cents. ([money.py](src/reviewdesk/money.py))
- **No row disappears.** If a row cannot be read, it is listed with its line number and the
  reason. ([intake.py](src/reviewdesk/intake.py))
- **The history cannot be rewritten.** Editing or deleting a decision is refused by the database
  itself, and not only hidden in the page. ([schema.sql](src/reviewdesk/schema.sql))

---

## 🧪 How it was tested

```bash
pip install -e ".[dev]"
pytest --cov=reviewdesk
```

There are **82 automated tests**, and GitHub runs them on Python 3.10 and 3.13 after every
push. They cover:

- every rule alone, also combined, and with a difference of a single cent
- German and English amounts, and amounts that must be refused
- empty files, wrong columns, files that are not text, broken quotes, files that are too large
- the full path: upload, open, decide, look at the history
- a second decision on the same invoice, a form sent from another website, and HTML hidden in a
  supplier name

---

## 🛠️ How this was built (honestly)

> [!IMPORTANT]
> **Would you approve an invoice if you did not know who sent it?** Me neither. So here is the
> sender: **Claude, an AI assistant, wrote the code, the tests, the diagrams and the first draft
> of the texts. ChatGPT made the small demo that came before and suggested the feature list.**

```text
┌──────────────────────────────────────────────────────────────────┐
│  INVOICE No. HONESTY-1                       STATUS:  APPROVED   │
├──────────────────────────────────────────────────────────────────┤
│  1 x  goal, rules, choices, every claim here    Rubaiya          │
│  1 x  first small demo and the feature list     ChatGPT          │
│  1 x  code, tests, diagrams, first text draft   Claude           │
├──────────────────────────────────────────────────────────────────┤
│  Checked against the order:   everything agrees                  │
│  Reviewer comment:            better to say it than to be asked  │
└──────────────────────────────────────────────────────────────────┘
```

| Job | 🤖 ChatGPT | 🤖 Claude | 🙋 Me |
|---|:---:|:---:|:---:|
| Decided to turn the demo into a real workflow | | | ✅ |
| Made the first small demo | ✅ | | |
| Suggested the features | ✅ | | |
| Chose to build them | | | ✅ |
| Wrote the code, tests and diagrams | | ✅ | |
| Added the strict amounts, the extra checks and the locked history | | ✅ | |
| Made the rule: **say honestly who did what** | | | ✅ |
| Owns this repository and every claim in it | | | ✅ |

Every single decision, with its reason and whose it was, is in
[How this was built](docs/how-this-was-built.md).

---

## 🚧 What it cannot do yet

- **There is no login.** The reviewer types a name, and the app believes it. That is why it only
  runs on your own computer. Real use would need accounts first.
- **One order, one invoice.** Partial deliveries and credit notes go to a person or are refused.
- **CSV only.** It does not read PDF invoices.
- **No real users.** Nobody has used it in a real office, so there are no numbers here about time
  or money saved.

---

## 🧱 My other projects

[RackPulse](https://github.com/rubak714/rackpulse) finds hardware faults in a simulated data hall,
and [DC Facilities Ops Lab](https://github.com/rubak714/dc-facilities-ops-lab) watches its power
and cooling. Both follow the same idea as this one: find the problem, explain it, let a person
decide, and write it down.

**License:** [MIT](LICENSE)
