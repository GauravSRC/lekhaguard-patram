# LekhaGuard walkthrough

English synthetic narration. Recorded Patram development output. Review actions are demonstrated on fictional data. The ledger example is illustrative.

## 00:00  The posting risk

Illustrative posting example and ledger risk.

What happens when a computer reads an invoice correctly, but still can't tell you what the number means? For a wholesaler's bookkeeper, confusing the amount paid with the amount due can put the wrong figure in the ledger.

## 00:15  Meet LekhaGuard

Recorded purchase invoice and model total.

This is LekhaGuard. Here's a fictional purchase invoice and a real reading from Patram, the document model. Look at the grand total. The digits match the page. But the model left out the printed label.

## 00:31  Check the source

Review panel, actual margin crop and read history.

So the review screen asks us to check the source. We can see exactly which part of the page was read again. The second pass keeps the surrounding text in view. It doesn't claim to pinpoint a single line.

## 00:48  Review and approve

Demonstration edit, pending fields and approval.

Let's verify the amount and record a reason. A correction stays separate from the original model answer. Until the open fields are resolved, export stays locked. After approval, the history travels with the reviewed record.

## 01:05  How Patram reads

Read, check, reread and decide. Calibration is separate.

How does that work behind the scenes? Patram reads the pixels. Rules check the format, the label, and the arithmetic. Uncertain fields share one extra read per page. A separate calibration set determines what can pass automatically.

## 01:22  The experiment

Frozen split diagram and supported field count.

We ran development and calibration on two hundred and sixty documents, including fictional invoices and public receipts. On the invoice development set, a single pass matched eight hundred and ninety eight of nine hundred supported values.

## 01:40  The cost of caution

Unsupported answers, review burden and calibration gate.

But it also accepted fifty five answers where the source didn't support an answer. The stricter checks caught those guesses. They also sent every clean invoice to review. Missing labels made the policy too cautious for automatic posting.

## 01:58  Receipt comparison

Logical calls alongside correct accepted amounts.

On development receipts, selective reading used sixty three calls instead of eighty. It accepted thirty nine correct answers, compared with thirty five for uniform reading. Simple checks alone accepted forty one. So another read didn't always help.

## 02:16  What comes next

Held-out status, printed labels and review link.

These are early results. The held out test is still pending. The next step is to connect each value to its printed label more reliably. Until then, the bookkeeper can see the evidence, make the decision, and keep your original record.
