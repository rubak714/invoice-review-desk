# How this was built (the honest version)

I would rather you hear this from me than guess it. Three were involved: me, ChatGPT and Claude.

## The short history

1. **An earlier demo.** ChatGPT (GPT-4) made a small Flask page for me, for a different
   application. You pressed a button, and it compared one fixed invoice with one fixed order.
2. **A plan.** I wanted something stronger to show as a Python and Flask workflow. ChatGPT
   suggested the feature list for "Invoice Review Desk", and I chose to go with it.
3. **This repository.** I gave Claude the old demo, the plan and my rules. Claude wrote the
   code, the tests, the diagrams and the first draft of these pages from scratch.

## Who decided what

| Decision | Whose | The reason behind it |
|---|---|---|
| Turn the invoice demo into a real workflow | **Me** | I wanted a stronger portfolio project that people can see as a Python and Flask workflow, and not only two buttons with fixed answers |
| Say openly who did what | **Me** | If I hide this, why would you trust the rest? |
| Same structure as my other projects, with diagrams and plain words | **Me** | You should be able to read any of my projects the same way |
| Upload CSV files, find missing orders, duplicates and wrong amounts | ChatGPT suggested, **I chose it** | These are the first things a person would check by hand |
| A person approves or rejects, with a comment | ChatGPT suggested, **I chose it** | The tool can see that 25 EUR are extra. It cannot know if somebody agreed to it on the phone |
| `Decimal` for money, SQLite for history, pytest for tests | ChatGPT suggested, **I chose it** | Exact amounts, a history that survives a restart, and proof that it works |
| Never pay anything, and call it automation and not AI | ChatGPT suggested, **I chose it** | It is a set of clear rules. Calling it AI would be a lie |
| Refuse an amount like `1.234` | Claude | In Germany it is a thousand, in England it is one and a bit |
| Check duplicates against earlier uploads too | Claude | A duplicate usually arrives next week, not in the same file |
| Three more checks: supplier, currency, order already billed | Claude | An invoice can have the right amount and still be wrong |
| Show rows that could not be read | Claude | An invoice that vanishes in silence is worse than an error |
| Decisions cannot be edited or deleted | Claude | Otherwise the history proves nothing |
| The look: ledger paper and rubber stamps | Claude | It is a desk for invoices, so it looks like one |

## What is not claimed

- No accounting team has used this. All companies, invoices and amounts are invented.
- There is no number here for time or money saved, because nobody measured it.
