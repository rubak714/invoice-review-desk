# How it works

New to invoices? Start with [the version for a ten year old](explained-for-a-ten-year-old.md).

Each file has one job, and the rules know nothing about the web or the database. That is why
they can be tested without starting anything.

```mermaid
flowchart LR
    command["__main__.py<br/>terminal command"] --> intake
    command --> rules
    web["web.py<br/>pages and forms"] --> store["store.py<br/>SQLite"]
    site["website<br/>in the browser"] --> playground["playground.py<br/>one invoice, step by step"]
    playground --> intake
    playground --> rules
    store --> intake["intake.py<br/>read the files"]
    store --> rules["rules.py<br/>six checks"]
    store --> schema[("schema.sql<br/>tables and triggers")]
    intake --> einvoice["einvoice.py<br/>XML invoices"]
    intake --> money["money.py<br/>exact amounts"]
```

The app, the terminal command and the website all use the same `rules.py`. There is no second
copy of a rule anywhere.

## What happens after "Check invoices"

```mermaid
sequenceDiagram
    actor P as Person
    participant W as web.py
    participant I as intake.py
    participant S as store.py
    participant R as rules.py
    P->>W: two files
    W->>S: save_upload
    S->>I: read both files
    I-->>S: invoices, orders, rows that could not be read
    S->>S: lock the database, load earlier invoices
    S->>R: check_batch
    R-->>S: findings for each invoice
    S->>S: save all of it, or nothing
    S-->>W: upload number
    W-->>P: results, open cases first
```

## The six checks

| Finding | When it appears |
|---|---|
| No matching order | The order number is empty, or it has no usable row in the order file |
| Possible duplicate | Same supplier and same invoice number, in this upload or an earlier one |
| Order already billed | A different invoice number for an order that already has an invoice, unless that invoice was rejected |
| Different supplier | The names differ after ignoring capital letters and extra spaces |
| Different currency | The codes differ. The amounts are then not compared, because 100 USD minus 100 EUR means nothing |
| Amount does not match | A difference of one cent or more |

Numbers are compared without spaces, dashes or capital letters, so `INV-1001` and `inv 1001`
are the same invoice. In rare cases two really different numbers could look equal this way.
Then a person looks at one invoice too many, which is the cheaper mistake.

## What is stored

```mermaid
erDiagram
    batches ||--o{ invoices : contains
    batches ||--o{ row_issues : "could not read"
    invoices ||--o{ findings : "flagged because"
    invoices ||--o| decisions : "decided once"
    invoices {
        text number
        text supplier
        integer cents
        integer order_cents
    }
    decisions {
        text verdict
        text reviewer
        text comment
        text decided_at
    }
```

The status of an invoice is not stored. It is worked out from its findings and its decision, so
the two can never tell different stories.

## Electronic invoices

The upload also takes one e-invoice as XML, in the two dialects of the European standard
EN 16931: UBL and CII. The German XRechnung uses both. [einvoice.py](../src/reviewdesk/einvoice.py)
reads the invoice number, the supplier, the order number, the currency and the total with VAT, and
compares that total with the order. It does not check if the file follows the whole standard, and
it does not open PDF files with XML inside.

## For other programs

- `GET /api/uploads/1` gives the results of upload 1 as JSON. Amounts are text, so that no program
  turns them into rounded numbers.
- `review-desk check invoices.csv orders.csv` prints the results in the terminal. It ends with 0 if
  all is fine, 1 if a person is needed, and 2 if a file cannot be used.
