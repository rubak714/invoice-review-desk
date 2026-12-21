# The whole project, explained for a ten year old

<img src="assets/story.svg" alt="Four pictures: we order pizza for 1,250 euros, a letter asks for 1,275 euros, the computer finds 25 euros, a person decides and writes down why" width="100%">

Your class orders pizza for the school party. It costs 1,250 euros, because it is a very big
school. You write that on a note and hang it on the wall. The note is called an **order**.

A week later a letter comes: "Please pay 1,275 euros." The letter is called an **invoice**.

Hmm. That is 25 euros more than on the note. Did the pizza shop make a mistake? Did a teacher
say on the phone that delivery costs extra? You cannot know that only by looking at the paper.

## What the computer does

It asks small questions, one after the other:

1. Can I read this letter?
2. Did we order this at all?
3. Have I seen this letter before?
4. Did somebody already send a letter for this order?
5. Is it from the right shop?
6. Is it the same kind of money? Dollars are not euros.
7. Is it the right amount, to the last cent?

If all answers are good, nobody has to look at the letter. That saves boring work.

## What the computer does not do

It does not decide about the strange letters, and it never pays. It only says: "Look, here are
25 euros too much." Then a person says yes or no and writes down why.

The answer goes into a notebook, written with a pen. There is no eraser. So next month
everybody can still see who decided and why.

## Four words for grown-ups

| In the story | In the office | In the code |
|---|---|---|
| The note on the wall | Purchase order | `Order` in [models.py](../src/reviewdesk/models.py) |
| The letter | Invoice | `Invoice` in [models.py](../src/reviewdesk/models.py) |
| A strange thing in the letter | Exception | `Finding` in [rules.py](../src/reviewdesk/rules.py) |
| The notebook without an eraser | Audit trail | `decisions` in [schema.sql](../src/reviewdesk/schema.sql) |

Now read the code. The comments that start with **Rubaiya explains** go on with this story.
