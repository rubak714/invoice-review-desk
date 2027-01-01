# AI or not? Five lessons from an invoice

This project has no AI in it. I still show it for AI jobs, because knowing when **not** to use AI is part of the work.
Claude wrote the first version of this page.

```mermaid
flowchart LR
    paper["A PDF or a photo"] -.->|"AI could read it<br/>(not built)"| fields["Number, supplier, amount"]
    file["A table or an XML file"] -->|code reads it| fields
    fields --> rules["Fixed rules compare<br/>invoice and order"]
    rules -->|all equal| done["Matched"]
    rules -->|something is different| person["A person decides"]
    person --> history[("History that<br/>nobody can edit")]
```

The dotted line is the only place where I would try AI.

## 1. A clear rule beats a clever model

**Picture it:** you do not ask a friend for an opinion on whether 1,275 is more than 1,250. You subtract.

A rule gives the same answer every time, costs nothing and can say why. An AI can be wrong in a new way each day.

<details><summary>💼 Interview question: when would you choose rules, and when AI?</summary>

Rules, when I can write down what "right" means. AI, when the input is messy, like a photo, free text or a voice, and nobody can
list all the cases.

</details>

## 2. AI is good at reading, not at deciding

**Picture it:** one person reads the letter aloud, another one checks the sums.

Many invoices arrive as a PDF or a photo. Turning the picture into text is called **OCR**, which means optical character
recognition. Finding the number, the supplier and the amount in this text is called **information extraction**. AI helps with both.
The comparison after it should stay with the rules.

My project [WardMatch](https://github.com/rubak714/wardmatch) works like this: an AI may read a messy line, and code compares.

<details><summary>💼 Interview question: what if the AI reads 1,275 as 1,215?</summary>

The comparison with the order would notice it, because 1,215 does not fit 1,250 either. But a wrong reading can also fit by
accident. So the page would have to show the picture next to the number.

</details>

## 3. "I do not know" is a good answer

**Picture it:** a cashier who cannot read the price tag asks, and does not invent a price.

`1.234` is a thousand in Germany, and one and a bit in England. The program refuses it and asks for the cents. With AI, the same
idea is called a **confidence threshold**: below a certain limit, a person takes over.

<details><summary>💼 Interview question: how would you choose the limit?</summary>

With examples where the right answer is known. I would count how many mistakes pass at each limit, and how much work is left for
people. Then the company decides which price it wants to pay.

</details>

## 4. A person in the loop needs a reason, not only a button

**Picture it:** a guard who waves everybody through is not a guard.

People get used to clicking "approve". So the page says what was compared, and a decision needs a written reason.

<details><summary>💼 Interview question: how would you notice that people only click?</summary>

I would look at the history: how fast are the decisions, and is the same reason copied every time? From time to time I would add a
test invoice with a known mistake.

</details>

## 5. Write down what happened

**Picture it:** a notebook written with a pen, without an eraser.

Every decision keeps a name, a reason and a time, and the database refuses to change it. This is called an **audit trail**. An AI
system needs the same, plus the version of the model and what it had read.

<details><summary>💼 Interview question: why does the database protect it, and not the page?</summary>

A page is only one door. Somebody could use another program. The rule in the database holds for every door.

</details>

[⬅️ Back to the README](../README.md)
