# HackerEarth entry draft

**Title**

LekhaGuard — Purchase invoices with evidence for every decision

**Theme**

Track 3 · Zero silent errors

**Description**

A bookkeeper needs the printed grand total even when a plausible competing amount is easier to read. LekhaGuard presents the source beside each decision, keeps conflicting observations visible and records corrections before CSV or JSON export. The interface supports English and Hindi.

Patram 1.5 reads page images. The study compares one pass, rule checks, uniform repetition and targeted rereading with a separate calibration split. The fixed plan covers 120 fictional invoices, 120 linked stress cases and 180 CORD receipts. An early Kaggle test loaded Patram on one T4 and returned tokens on four reads. None passed structured validation. The revised reader awaits GPU verification. No benchmark performance is claimed. The current public review workflow uses engineering fixtures. Live uploads are disabled.

**Links**

- [Workspace](https://lekhaguard-patram.vercel.app/demo)
- [Evaluation and diagnostic](https://lekhaguard-patram.vercel.app/evaluation)
- [Source](https://github.com/GauravSRC/lekhaguard-patram)
- [Current silent engineering preview](https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/review-preview.mp4)
- [Earlier fixture recording](https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/fixture-walkthrough.mp4)
- **Final public video URL** — pending the verified model walkthrough and owner hosting.

**Reviewer instructions**

Open the workspace and review the flagged total. Choose 16520.00, record why, approve the export and inspect the original and revised amounts. The evaluation view separates diagnostics from measured outcomes.

For reproduction, clone the repository and check out 36f4c52a99d9b8c70454dc481bbcbe0e1cd1b84c. Use Python 3.12, install `python -m pip install -e ".[dev]"` and run `python -m pytest -q`. CPU scoring uses `python scripts/evaluate.py --mode replay --run-dir TRUSTED_RUN_FOLDER`. Fresh CUDA inference requires the approved model and `python -m pip install -r requirements/kaggle.txt`. Run `python scripts/evaluate.py --mode fresh --config configs/eval_frozen.yaml`. The default is smoke and the final test is off. See MANUAL_STEPS.md for the Kaggle export.
