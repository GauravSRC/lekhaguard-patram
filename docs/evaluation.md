# Evaluation protocol v3

Can an uncertainty-triggered second read improve reliable acceptance compared with single and uniform reads at a common maximum cost? The [candidate implementation](https://github.com/GauravSRC/lekhaguard-patram/tree/75f1caf6b2abf62296ec1990f6f1fe634bf9379f) fixes the protocol before testing. No paired results exist.

## Measured diagnostic history

An earlier reader at d9a6e67 classified four answers as malformed. The parser combined syntax and schema failures. The supplied later notebook (2) and both ZIPs carry the same smoke invocation 6d312aa31af345b8ba9d19946de2dbf1 at 36f4c52a99d9b8c70454dc481bbcbe0e1cd1b84c. All 24 receipt entries matched. The runtime loaded the model in 36,665 ms on one T4. CUDA peak allocation during smoke was 7,781,769,216 bytes.

| Development input | Input tokens | Generated tokens | Generation ms | Unclear / requested |
| --- | ---: | ---: | ---: | ---: |
| Clean fictional invoice | 2,583 | 72 | 10,524 | 8/8 |
| Invoice margin crop | 2,136 | 14 | 3,163 | 1/1 |
| CORD receipt | 2,089 | 21 | 3,486 | 2/2 |

The three document kinds were correct. All three replies parsed. Under pairs-2 an ambiguous empty value identifies the unclear branch. The original wire text is unavailable. The crop retained 90.0% of the page, including the total. The document decisions were both abstain. The importer excludes this run. There are no benchmark calls, predictions, thresholds or automatic documents. The public example uses the original development page and observations with replayed field reasons. It is excluded from the result collection.

## Controlled comparison

Before smoke, make at most 12 diagnostic calls in 12 minutes in the Kaggle notebook. Use three clean development layouts and white controls. Compare the unmasked identifier question, a short JSON request, the previous pairs prompt and the compact prompt. Each JSON pair uses identical text and pixels with the grammar off and on. The selected reader must supply a correct required field on each of three layouts. The blank may neither repeat an invoice ID in the plain control nor return values in the structured control. Record the result even if unsuccessful. Gold is accessed after generation. Compare valid parsing, usable formats and exact matches separately.

Then require the original fresh three-call smoke. The invoice must match at least two required fields including ID or total. The actual crop and receipt each need a numeric candidate. This proves only basic functionality. The cost estimate uses only a successful smoke's measured output lengths and page times. At most 1,296 benchmark reads at the default cap, with probe and smoke separate. No estimate comes from the all-unclear run.

## Data and information available

The [data card](data_card.md) specifies 120 fictional sources in 12 families, each paired with one stress case. Invoice cases split 120/60/60 by layout, CORD 40/40/100 by official split. The 420 cases span 432 pages. Each case contributes to all arms. Unknown CORD annotations contribute no scored fields. Erased synthetic amounts and unsupported documents have explicitly unsupported fields. The scorer treats automatic guesses on those fields as errors. English invoices and Indonesian receipts do not establish Hindi reading quality.

The reader receives pixels, the requested keys and fixed instructions. The runtime does not receive OCR, gold boxes or reference labels. Image bytes, dimensions, prompt, version, decoding mode and token cap identify calls within the frozen experiment. Case order and split assignment do not change after a failure. The earlier Kaggle renderer and local renderer produced distinct hashes on identical case specifications. The importer checks all 420 cases against one complete preregistered set in configs/expected_splits.json or configs/kaggle_image_hashes.json. A new renderer needs review before publication.

## What the arms do

| Arm | Read plan | Decision |
| --- | --- | --- |
| B0 | First full page | Accept a nonempty structured candidate without role checks |
| B1 | Reuse B0 | Checks and calibrated cutoff |
| B2 | B0 plus uniform full-page repetition | Checks and calibrated cutoff |
| B3 | B0 plus an optional targeted reread | Checked reference with cutoff 99 |
| B4 | Reuse B3 | Checks and calibrated cutoff |

All arms share B0. The policy selects uncertain fields and includes associated amounts when arithmetic fails. B3 requests them together, never revealing the first answer. It trims only light margins around the extent of contrasting pixels, padded by at least 12 pixels. Extent, corner and area checks can force the full page. This is a margin heuristic and cannot locate a field. Low contrast can still hide ink. No separate locator call is made. The default limit is one extra read per page per rereading arm. Full pages and crops record pixels, time, tokens, page, targets, reason and region. The physical experiment separately counts B0 plus new B2 and B3 calls. A logical arm total includes shared calls. Neither is a direct timing of a deployed user request.

## Observation and decision rules

All observations remain in order. Each field cites the actual input that supplied its chosen pair. The label and value are model observations with no verified word box. The first usable candidate is retained. A same-page absent or invalid-format candidate may recover on a well-labeled valid repeat. A missing repeat after a valid candidate, explicit ambiguity, contrary valid values, a buyer in the seller position, an amount labeled as tender, malformed output or provider error remain visible. Unsupported identity prevents checked acceptance. A missing required field blocks the document. A clean optional absence stays null. The printed total is never replaced by a calculation. The separate business check compares subtotal less discount plus tax against total within 0.01 when every term is available.

Risk is an ordinal rank. Repeated valid agreement scores 5, single amounts 15, other singles 20, recovery 30 and vetoes 100. Agreement can repeat the same mistake. B1, B2 and B4 use identical calibration data and the grid 5/15/20/30 per domain. Development and calibration rows are pre-cut. On calibration maximize accepted count with zero observed accepted errors and at least 10 accepted fields from five distinct sources. The recovery cutoff also requires five accepted recoveries from three distinct sources. Break ties toward the lower cutoff. Insufficient evidence sets -1, disabling automatic acceptance. These pilot minima provide no statistical safety guarantee. Freeze evidence, thresholds, counts and all protocol identities before one authorized test. After test exposure label new runs as retests.

## Reporting and verification

Accuracy is correct accepted / accepted, undefined with no accepts. Attempted and planned coverage use their respective field opportunities. Review, abstention and human action use attempted opportunities. Report incomplete and failed attempts, required-field and document outcomes, automatic document accuracy, false review on clean cases, business agreement, failure cases and stress slices including hostile instructions. Test sweeps are descriptive and display only field measures. Whole-document decisions use the actual stored cutoff. Report paired source-group bootstrap intervals on nondegenerate accepted outcomes. With zero errors the one-sided 95% upper bound is 1 − 0.05^(1/n) for n accepted independent sources. This assumes independent comparable groups and cannot guarantee individual field reliability. Three held-out layouts and paired variants limit generalization.

Smoke times cover foreground calls in the Kaggle process, measured separately from cold load. No service queue time was measured. The estimate allows two rereading arms, 20% overhead and three loads. Stop at the configured budget. Checkpoints preserve interruptions, prior failures and invocation-specific diagnostics. The current export receipt hashes each member and matches the export status. Hashes check consistency. They cannot attest that inference occurred. The importer requires the owner's completed bundle and independently replays the decisions and scores. The first three development invoices in fixed order provide representative B3 examples, including failures. They never stand in for a live B4 service.

See the [commands](../README.md) and [handoff](../MANUAL_STEPS.md). For a judge CUDA run install a compatible Torch/torchvision pair and `python -m pip install -r requirements/kaggle.txt` from a clean implementation checkout. Set HF_TOKEN through a secret store. Fresh mode defaults to smoke. A separate external YAML with profile full can run development and calibration. Enable run_locked_test only after reviewing the lock. For CPU replay use a trusted unpacked evidence directory and `python scripts/evaluate.py --mode replay --run-dir PATH`. Replay verifies scoring and never invokes Patram.
