# Walkthrough and recording plan

The current silent preview is `submission/review-preview.mp4`. The earlier `submission/fixture-walkthrough.mp4` is retained as an old fixture recording. Neither is the final real-model walkthrough.

## Current preview voiceover

“Cash received and the invoice total can both look plausible. This example is a fictional engineering fixture. The bookkeeper checks the printed label and corrects seventeen thousand to sixteen thousand five hundred and twenty. The application retains the original proposal, the corrected value and a reason. A missing required field prevents approval. New uploads are unavailable. The first Patram run returned tokens on four smoke calls, but none passed structured validation. Benchmark accuracy remains unknown.”

## Final recording after verification

Record a maximum of 170 seconds. Use the first eligible development example and a genuine review or failure selected in fixed development order. If the run has no example of one outcome, say so. Do not substitute a fixture.

| Time | Screen | Narration |
| --- | --- | --- |
| 0–20 s | Workspace and printed source | “I need to enter the supplier’s bill, but there may be several amounts on this page. I want to see why each value was chosen before I export.” |
| 20–55 s | First recorded development invoice, field history and page | “This is a prior Patram reading. Here is the chosen value, the label it returned and the page it read. A repeat can use a tighter view of the page. The region shows the input area.” |
| 55–95 s | Actual failure or review and audit trail | “This field needs a decision. I check the original, record the reason and review the arithmetic separately. My edit stays outside the model score.” Show the actual observed failure and name its field. |
| 95–140 s | Evaluation and run manifest | Read the exact B0, B2 and B4 correct/accepted counts, attempted case counts, coverage, calls and time. State whether the measured trade-off supports the hypothesis. Say “undefined” for zero accepted answers. |
| 140–170 s | Limitations and repository | “Thirty held-out fictional source invoices across three layouts make this a pilot. CORD receipts test transfer. The interface languages do not establish language accuracy.” Show a new input only after hosted verification. |

The owner controls narration, public video hosting and the final form. The single video URL field is in hackerearth_fields.md.
