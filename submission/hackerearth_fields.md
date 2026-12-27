# HackerEarth entry for owner review

**Title**

LekhaGuard | Review purchase invoices against the printed page

**Theme**

Track 3 · Zero silent errors

**Description**

A small wholesaler's bookkeeper needs the actual invoice total, even when a nearby amount looks just as plausible. LekhaGuard puts each proposed field beside its source page. A reviewer can inspect a second read, resolve or defer a field, explain a correction and approve a CSV or JSON snapshot. Original observations stay visible and separate from human changes. The review interface supports English and Hindi.

Patram 1.5 is the sole document reader. The experiment compares a single pass, rules, uniform repetition, uncertainty-triggered rereading and a calibrated acceptance threshold. It shares initial reads and counts extra calls. The frozen plan covers 120 fictional source bills, 120 paired stress variants and 180 CORD receipts.

The current demo opens a real development failure. On Kaggle all three responses parsed, yet all 11 observations were unclear. The 420-case evaluation was blocked before inference. No accuracy, coverage or time savings are claimed. Live uploads are unavailable. A controlled development comparison is ready for GPU verification.

**Links**

- [Review workspace](https://lekhaguard-patram.vercel.app/demo)
- [Evaluation](https://lekhaguard-patram.vercel.app/evaluation)
- [Source](https://github.com/GauravSRC/lekhaguard-patram)
- [Silent walkthrough of the recorded abstention, simulated human review and labeled fixture](https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/review-preview.mp4)
- [Pitch PDF](https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/pitch.pdf) · [Write-up](https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/writeup.pdf)

**Reviewer instructions**

Open Grand total and select Show reread area. Compare the amount with the printed page. The reader abstained. Review value lets you enter a correction. Export stays locked until all pending fields are resolved. To explore a conflicting amount, select KT-2481 in Inbox. It is a separate illustrative fixture.

For CPU verification, clone main or open the source ZIP. From its root with Python 3.12 install `python -m pip install -e .` then run `python scripts/replay_smoke.py`. For a fresh CUDA run use a clean Git checkout of 75f1caf6b2abf62296ec1990f6f1fe634bf9379f with authorized model access and a compatible CUDA Torch stack. Run python -m pip install -r requirements/kaggle.txt then python scripts/evaluate.py --mode fresh --config configs/eval_frozen.yaml. See MANUAL_STEPS.md for the notebook and test authorization procedure.

**Owner checklist**

This draft describes a blocked evaluation. Update the measurements and video only after an actual run. Review both PDFs, attach the editable presentation or PDF as required, and confirm the portal accepts the video link. No entry was submitted.
