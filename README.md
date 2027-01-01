<div align="center">

<img src="docs/assets/logo.svg" alt="Invoice Review Desk" width="600">

**A small Python and Flask workflow that checks invoices against purchase orders and sends
the odd ones to a person, with the reason.**

[![CI](https://github.com/rubak714/invoice-review-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/rubak714/invoice-review-desk/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20to%203.13-1b2f4b?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/flask-3.1-1b2f4b?logo=flask&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-17653f)](LICENSE)

**[▶ Play with it in your browser](https://rubak714.github.io/invoice-review-desk/)**

[See the app](#-see-the-app) ·
[Quick start](#-quick-start) ·
[What it checks](#-what-it-checks) ·
[How it was tested](#-how-it-was-tested) ·
[Who built this](#%EF%B8%8F-how-this-was-built-honestly) ·
[For a ten year old](docs/explained-for-a-ten-year-old.md) ·
[How it works](docs/how-it-works.md)

</div>

---

## 👋 Hi, I am Rubaiya

Imagine an invoice for 1,275 EUR. The order said 1,250 EUR. Is it a mistake, or did somebody
agree to pay for delivery on the phone?

A computer can find the 25 EUR in a millisecond. It cannot know about the phone call. So this
project splits the work: **the tool finds and explains the difference, and a person decides.**
It never pays anything.

<img src="docs/assets/story.svg" alt="Four pictures: we order pizza for 1,250 euros, a letter asks for 1,275 euros, the computer finds 25 euros, a person decides and writes down why" width="100%">

If this picture makes sense to you, you already understand the project. The
[long version for a ten year old](docs/explained-for-a-ten-year-old.md) uses the same story.

It is workflow automation with clear rules. It is not artificial intelligence, and I will not
call it that to sound modern. All companies and amounts in here are invented.

Why I left AI out, and where it would help: [five lessons](docs/ai-or-not.md). Three choices that wait
for me: [my decisions](docs/my-decisions.md).

---

## 🎮 Try to trick it

On the [website](https://rubak714.github.io/invoice-review-desk/) you write an invoice yourself and
watch the computer ask its seven questions. Send one twice. Change one letter in the name. Write
`1.250` as the amount. The website runs the same Python files as the app, inside your browser.

<img src="docs/assets/website.png" alt="The website: three orders on a wall, an invoice you can edit, seven answered questions, and the buttons to approve or reject" width="100%">

---

## 👀 See the app

**The results page.** Open cases come first, and each one says what was compared.

<img src="docs/assets/results.png" alt="Results for nine sample invoices: six need review, each with a written reason, and three matched" width="100%">

**One invoice, next to its order.** The line that differs is marked. Approve or reject needs a
name and a reason.

<img src="docs/assets/invoice-open.png" alt="Invoice INV-1003 over 1,275.00 EUR beside its order over 1,250.00 EUR, with the decision form below" width="100%">

**The overview.** What happened so far, for somebody with ten seconds.

<img src="docs/assets/overview.png" alt="Two bar charts: where the invoices ended up, and why a person was asked" width="100%">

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
review-desk --demo
```

Open http://127.0.0.1:8080 and press **A normal day**. Nine sample invoices are checked, and six
of them need you. Then press it a second time and see what the duplicate check thinks of that.

The demo forgets everything when you stop it. Without `--demo`, the desk keeps its history in
`review_desk.sqlite3`.

No browser? Check two files in the terminal:

```bash
review-desk check src/reviewdesk/sample_data/invoices.csv src/reviewdesk/sample_data/purchase_orders.csv
```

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

### Five details worth a look

- **It does not guess amounts.** `1.234,56` and `1,234.56` both work. But `1.234` is a thousand
  in Germany and one and a bit in England, so the tool asks for the cents. ([money.py](src/reviewdesk/money.py))
- **No row disappears.** If a row cannot be read, it is listed with its line number and the
  reason. ([intake.py](src/reviewdesk/intake.py))
- **The history cannot be rewritten.** Editing or deleting a decision is refused by the database
  itself, and not only hidden in the page. ([schema.sql](src/reviewdesk/schema.sql))
- **It helps with typing mistakes.** PO-2999 does not exist, but PO-2004 has the same supplier and
  the same amount. The tool suggests it and lets you decide. ([rules.py](src/reviewdesk/rules.py))
- **It reads e-invoices.** One XML invoice in the UBL or CII format, which the German XRechnung
  uses, goes through the same checks. ([einvoice.py](src/reviewdesk/einvoice.py))

---

## 💬 Four questions, my answers

**Why invoices?** Everybody understands a bill that is wrong. So I can show how a workflow handles
a mistake, without explaining a complicated business first.

**Which problem matters most?** For me, the duplicate. A wrong amount costs the difference, but a
duplicate costs the whole invoice again.

**Is one cent really a problem?** The app flags every cent. I prefer to start strict. If people get
too many small cases, a company can allow a small difference later.

**Why does a person decide?** The app sees the paper, but not the phone call. And somebody must be
able to explain the decision later.

<sub>Claude drafted these answers. I read them, agree with them, and stand behind them.</sub>

---

## 🧪 How it was tested

```bash
pip install -e ".[dev]"
pytest --cov=reviewdesk
```

There are **140 automated tests**, and GitHub runs them on Python 3.10 and 3.13 after every
push. They cover:

- every rule alone, also combined, and with a difference of a single cent
- German and English amounts, and amounts that must be refused
- empty files, wrong columns, files that are not text, broken quotes, files that are too large
- the full path: upload, open, decide, look at the history
- eight people who upload or decide at the very same moment
- 5,000 random amounts and 1,000 damaged files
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
| Asked for the website to play with and the ten year old test | | | ✅ |
| Made the rule: **say honestly who did what** | | | ✅ |
| Owns this repository and every claim in it | | | ✅ |

The comments that start with "Rubaiya explains" were drafted by Claude in my tone, because I wanted
code that talks to its reader. Every decision, with its reason and whose it was, is in
[How this was built](docs/how-this-was-built.md).

---

## 🚧 What it cannot do yet

- **There is no login.** The reviewer types a name, and the app believes it. That is why it only
  runs on your own computer. Real use would need accounts first.
- **One order, one invoice.** Partial deliveries and credit notes go to a person or are refused.
- **No PDF.** It reads CSV tables and XML invoices, one XML file at a time. It does not check if an
  e-invoice follows the whole standard.
- **No real users.** Nobody has used it in a real office, so there are no numbers here about time
  or money saved.

---

**License:** [MIT](LICENSE)
