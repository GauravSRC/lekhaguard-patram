# HackerEarth form copy

## Project title

LekhaGuard | Verify purchase invoices against the printed page

## Theme

BharatGen Patram Innovision · Track 3 · Zero silent errors

## Short description

LekhaGuard helps a bookkeeper check Patram 1.5 invoice readings against the original page, resolve uncertain amounts and approve an export that preserves every change.

## Project description

A wholesaler's bookkeeper needs to know what an amount means before posting it. On our opening invoice, Patram 1.5 reads 9,892.05 twice but leaves out the label linking it to the grand total. LekhaGuard shows the original page, the reread region and the reason to check. A reviewer can correct or confirm a field, record a reason and approve CSV or JSON only when the open issues are resolved. Original model observations stay separate from human corrections. The interface supports English and Hindi.

Patram alone reads the pixels. We compared single-pass extraction, rule checks, uniform repetition, selective rereading and a calibrated policy. Uncertain fields share one extra call per page. A frozen plan pairs fictional invoices with stress variants and includes public Indonesian CORD v2 receipts.

The Kaggle run covered 160 development and 100 calibration cases. On development invoices, a single pass matched 898 of 900 supported values and accepted 55 of 60 unsupported answers. Selective rereading with checks let none of those guesses through, but every clean invoice needed human review. Calibration disabled automatic invoice acceptance. On 40 development receipts, selective rereading used 63 calls against 80 for uniform repetition, accepting 39 correct amounts against 35. Checks alone accepted 41 in 40 calls.

The demo replays actual recorded reads. The 160-case held-out test and live uploads remain unavailable. The next experiment will evaluate stronger links between labels and values and measure bookkeeper review time.

## Links for the form

- Demo  https://lekhaguard-patram.vercel.app/demo
- Results  https://lekhaguard-patram.vercel.app/evaluation
- Repository  https://github.com/GauravSRC/lekhaguard-patram
- Downloadable MP4  https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/review-preview.mp4
- Presentation  https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/pitch.pdf
- Two-page brief  https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/writeup.pdf

## Instructions for judges

Open the demo without signing in. Compare Grand total with the page, choose Show reread area, then Review value. Record the reason for your decision. Export requires resolving all pending fields. Open Evaluation to switch datasets and splits. The source and evidence archives both support CPU replay. With Python 3.12, run `python -m pip install -e .` followed by `python scripts/pilot.py` from the extracted folder. MANUAL_STEPS.md covers fresh GPU inference for authorized users.

## Owner checklist before submission

1. Upload the narrated video to YouTube using the accompanying title, thumbnail and description. Open the watch link in a signed-out browser and paste that link into the form's video field.
2. Attach the editable pitch with speaker notes or the matching PDF according to the field's accepted formats. Use the project brief, source archive, public evidence archive and recorded invoice screenshot where requested.
3. Review any participant-specific details and declarations. Keep the private notebook, Kaggle diagnostics, raw outputs and credentials out of the form. The evidence ZIP in this release contains the public replay.
4. The supplied numbers cover development and calibration. If the final test is run before submission, regenerate the release from the verified return before changing the claims.
