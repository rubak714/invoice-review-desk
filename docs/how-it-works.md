# How it works

Each file has one job, and the rules know nothing about the web or the database. That is why
they can be tested without starting anything.

```mermaid
flowchart LR
    web["web.py<br/>pages and forms"] --> store["store.py<br/>SQLite"]
    store --> intake["intake.py<br/>read the CSV files"]
    store --> rules["rules.py<br/>six checks"]
    intake --> money["money.py<br/>exact amounts"]
    rules --> money
    store --> schema[("schema.sql<br/>tables and triggers")]
```

## What happens after "Check invoices"

```mermaid
sequenceDiagram
    actor P as Person
    participant W as web.py
    participant I as intake.py
    participant S as store.py
    participant R as rules.py
    P->>W: two CSV files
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
