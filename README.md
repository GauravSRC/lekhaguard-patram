# LekhaGuard

**Review a purchase invoice against the printed page before it reaches the ledger.**

[Open the workspace](https://lekhaguard-patram.vercel.app/demo) · [Explore results](https://lekhaguard-patram.vercel.app/evaluation) · [Watch the 2:34 walkthrough](https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/review-preview.mp4) · [Pitch](submission/pitch.pdf) · [Two-page brief](submission/writeup.pdf)

BharatGen Patram Innovision · Track 3 · Zero silent errors

On invoice **FX-11-301**, Patram 1.5 read **INR 9,892.05** twice. The digits match. The model left out the printed label. A wholesaler's bookkeeper still needs to know whether that number is the grand total, a subtotal or an amount already paid. LekhaGuard shows the original page, the reason for review and the model's exact input on the second pass.

[![Recorded Patram development invoice with grand total selected and a missing label warning](submission/screenshots/recorded.png)](https://lekhaguard-patram.vercel.app/demo)

## Try it in one minute

1. Open **Grand total** and choose **Show reread area**. The highlighted area is the model's input. It may cover most of the page.
2. Select **Review value**. Compare the printed role, enter `9892.05` and record why you removed the comma. The original `9,892.05` remains in the history.
3. Try **Export** with unresolved fields. Resolve them against the page, then approve a CSV or JSON snapshot. Editing again invalidates approval.
4. Open **Inbox** for other recorded examples, an earlier all-unclear run and separately labeled engineering fixtures. Switch to Hindi or try the phone layout.

**Available now** · Three recorded development invoices, human review in the browser tab, CSV and JSON export, [paired comparisons](https://lekhaguard-patram.vercel.app/evaluation) and offline CPU replay. A hosted reader for new documents is unavailable. Please use the fictional examples.

## What the pilot found

The notebook scored **160 development and 100 calibration cases** on Kaggle. The policy is frozen. The remaining **160 held-out cases have not run**. All numbers in this table are development results before applying learned thresholds.

| Policy | Invoices correct / accepted | Coverage of 960 fields | Calls | Receipts correct / accepted | Coverage of 68 amounts | Calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 · One pass | 898 / 955 | 99.5% | 126 | 63 / 66 | 97.1% | 40 |
| B1 · Checks | 1 / 1 | 0.1% | 126 | **41 / 41** | **60.3%** | **40** |
| B2 · Uniform reread | 0 / 0 | 0.0% | 252 | 35 / 35 | 51.5% | 80 |
| B3 · Adaptive reread | 1 / 1 | 0.1% | 252 | 39 / 39 | 57.4% | 63 |
| B4 · Before calibration | 1 / 1 | 0.1% | 252 | 39 / 39 | 57.4% | 63 |

**Invoices.** On 120 cases from 60 fictional sources, one pass matched 898 of 900 supported values. It also accepted 55 of 60 unsupported answers. The adaptive policy passed none of those guesses, but sent **all 60 clean invoices** to review. It used as many calls as uniform rereading. Missing label evidence prevented useful automation. Calibration disabled automatic invoice acceptance.

**Receipts.** On 40 Indonesian CORD v2 receipts, adaptive rereading used 17 fewer calls than uniform rereading and accepted four more correct amounts. Simple checks did better on both measures. The 39 correct adaptive acceptances came from 22 sources. Even with no observed error, the one-sided 95% upper bound on source error is 12.7% under independence.

Coverage is accepted fields divided by scored opportunities. Precision is undefined with no acceptances. B4 shares B3 reads and uses its new threshold only on the held-out test. Calls in the table include shared first reads. Across both completed splits, **776 physical benchmark calls** produced 1,300 paired rows. Five invalid responses across two cases remain in the counts.

[Detailed results, failures and uncertainty](docs/evaluation.md) · [Run manifest](apps/web/public/evidence/manifest.json) · [Interactive charts](https://lekhaguard-patram.vercel.app/evaluation)

## How a decision is made

```mermaid
flowchart LR
  A[Rendered page] --> B[Patram 1.5]
  B --> C{Format, role and arithmetic}
  C -->|Uncertain| D[One grouped reread]
  D --> E[Decision policy]
  C -->|Clear| E
  E --> F[Accept, review or abstain]
  F --> G[Bookkeeper approval]
  G --> H[CSV or JSON snapshot]
```

Only Patram reads document pixels. It receives neither reference labels nor OCR text. The reread trims margins when possible and otherwise keeps the page. The system preserves disagreements and never replaces a printed amount with a calculation. Model observations, policy decisions and human edits remain separate.

## Reproduce the pilot on CPU

Use Python 3.12 in an isolated environment. From this repository or either extracted archive run the following commands.

```sh
python -m pip install -e .
python scripts/pilot.py
```

The replay reconstructs decisions from [saved calls](evidence/calls.jsonl), validates the paired arms and calibration lock, recomputes costs and metrics and checks the displayed results and invoice hashes. It requires no GPU, model access or private diagnostics. It does not regenerate text from pixels.

For new inference use the [Kaggle handoff](MANUAL_STEPS.md) and [evaluated code](https://github.com/GauravSRC/lekhaguard-patram/tree/75f1caf6b2abf62296ec1990f6f1fe634bf9379f). The reviewed reader ran with `compact-3`, `lmfe-v1`, `nf4_fp16` and one T4. Keep the implementation pin when changing the website.

### Run locally

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
cd apps/web
npm ci
npm run dev
```

Open [localhost:3000/demo](http://localhost:3000/demo). The Next.js client uses the same versioned result contract as the Python reader. [Deployment and live-mode gates](docs/deployment.md) cover the optional backend. Hindi is a UI translation. Document accuracy in Hindi, processing real customer invoices and time saved by customers remain unmeasured.

## Submission kit

[Presentation PDF](submission/pitch.pdf) · [PowerPoint with speaker notes](submission/pitch.pptx) · [Brief](submission/writeup.pdf) · [Narrated MP4](https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/review-preview.mp4) · [Transcript](submission/demo_script.md) · [Screenshots](submission/screenshots/) · [Screenshot captions](submission/screenshots.md) · [Source ZIP](https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/lekhaguard-source.zip) · [Evidence ZIP](https://github.com/GauravSRC/lekhaguard-patram/raw/refs/heads/main/submission/lekhaguard-evidence.zip) · [Verification record](submission/checks.json)

[Model card](docs/model_card.md) · [Data card and CORD attribution](docs/data_card.md) · [Project status](PROJECT_STATUS.md) · [Release history](COMMIT_PLAN.md)
