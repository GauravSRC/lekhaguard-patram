# LekhaGuard

Evidence-first purchase-document review for small wholesalers. Track 3, Zero silent errors, [Patram Innovision](https://bharatgen.hackerearth.com/).

**[Review the recorded abstention](https://lekhaguard-patram.vercel.app/demo)** · [Evaluation](https://lekhaguard-patram.vercel.app/evaluation) · [Current walkthrough](submission/review-preview.mp4) · [Status](PROJECT_STATUS.md) · [Owner steps](MANUAL_STEPS.md)

A wholesaler's bookkeeper needs the printed grand total. The default example opens the actual fictional invoice used on Kaggle. Select Grand total and **Show reread area**. The model supplied no amount. A reviewer can enter the printed value, record a reason, then resolve the remaining fields and approve an export. The Inbox also contains separate illustrative fixtures, including one with competing amounts.

**What happened on Kaggle**
The [earlier smoke](apps/web/app/generated/legacy-smoke.json) failed structured validation four times. In the [later run](apps/web/public/evidence/development-smoke.json), all three responses parsed. Patram marked all 11 observations unclear. Both documents were withheld. No benchmark cases ran (0/420). No locked policy, accepted accuracy, coverage, speedup or working live upload has been established. The candidate compact reader still needs a controlled GPU run.

![Development smoke with all fields withheld](submission/screenshots/recorded-smoke.png)

## What is being tested

Can a targeted contextual re-read reduce accepted errors at a useful automation rate under the same maximum call budget? Compare one pass, validation rules, uniform whole-page repetition, adaptive margin trimming or a full-page fallback and a calibration-selected rule cut. The source image controls the answer. The extraction and printed arithmetic checks are separate. A repeated answer can repeat a mistake.

| Evidence | Development | Calibration | Test |
| --- | ---: | ---: | ---: |
| Fictional invoice sources | 60 | 30 | 30 |
| Paired stress variants | 60 | 30 | 30 |
| CORD v2 receipts | 40 | 40 | 100 |

Kaggle prepared 420 cases spanning 432 pages. Smoke is separate from benchmark attempts. Four selected CORD receipts lack both scored annotations. Unannotated fields are unscored. Thirty target test sources from three held-out layouts are a small pilot. No customer data, Hindi-document accuracy, handwritten coverage or savings claim. [Protocol and limitations](docs/evaluation.md) · [Data and attribution](docs/data_card.md) · [Model gate](docs/model_card.md) · [Prior work](docs/related_work.md) · [Licences](docs/licenses.md).

## Run the review app

Use Node 22 and Python 3.12. Reviewing saved examples requires no account or environment variables.

~~~sh
cd apps/web
npm ci
npm run check
npm run lint
npm test
npm run build
npm start
~~~

Open http://localhost:3000/demo. Inbox selects a sample. With focus on a workspace control use J or K to select a field and E to edit. Changes clear export approval. Review changes stay in the tab. Use CSV for a flat export or JSON for original results and history. This application does not make payments, file taxes or replace a ledger.

## CPU verification

From the repository root create a virtual environment and activate it. On Windows use .venv\Scripts\Activate.ps1 after python -m venv .venv.

~~~sh
python -m pip install -e ".[dev]"
python scripts/replay_smoke.py
python -m pytest -q
python -m playwright install chromium
python scripts/browser.py --base http://localhost:3000
~~~

The replay command verifies the public smoke report, page digest, crop, ambiguous observations and abstention. The original raw decoded suffixes were never stored. The program replays field explanations from the parsed reads. It cannot recover missing values or produce evaluation metrics.

CPU tests include a labeled fake reader confined to temporary test directories. PGlite runs the migration against two simulated auth identities. The web app was also exercised against the public workspace.

To regenerate the public inputs with Internet access and several GB of free temporary storage, run

~~~sh
python -c "from pathlib import Path; from lekhaguard.data import prepare; print(len(prepare(Path('outputs/cpu'),Path('.local'),20261226)))"
~~~

## Kaggle and reproduction

[Run instructions](MANUAL_STEPS.md) · [Evaluation](docs/evaluation.md). Export the candidate from commit 75f1caf6b2abf62296ec1990f6f1fe634bf9379f. Leave the test switches off until the policy is frozen.

~~~sh
python scripts/export_notebook.py --ref 75f1caf6b2abf62296ec1990f6f1fe634bf9379f
python scripts/inspect_run.py PATH_TO_EVIDENCE_ZIP
python scripts/evaluate.py --mode replay --run-dir TRUSTED_RUN_FOLDER
python scripts/evaluate.py --mode fresh --config configs/eval_frozen.yaml
python scripts/import_kaggle_results.py PATH_TO_EVIDENCE_ZIP --repo-ref 75f1caf6b2abf62296ec1990f6f1fe634bf9379f --precision nf4_fp16
~~~

For a future complete evaluation, the separate scoring replay works on CPU with recorded predictions. Fresh inference needs a clean checkout, authorized model access and a compatible CUDA installation. The owner runs experiments on Kaggle. The public importer requires a complete locked evaluation. Rebuild and verify the website after import. Generate review assets with python scripts/submission.py and python scripts/package.py.

## Architecture and privacy

- apps/web is Next.js, TypeScript, CSS and Motion. packages/contracts holds versioned schemas, currently v2.
- python/lekhaguard shares pixel-only rendering, Pydantic validation, checks, crop selection, rule ranking, scoring and experiment locks between Kaggle and the proposed Space.
- The optional backend uses authenticated private Supabase storage and a Gradio Space. The file goes straight to storage. An opaque ticket starts a bounded job and the browser polls its own protected record. See [deployment guide](docs/deployment.md) and .env.example. The hosted backend is unverified.
- Accept only fictional or authorized public material. Never upload real identity, bank or medical records. PDF, PNG and JPEG are limited to 10 MB. The renderer supports five pages and the proposed native demo accepts one page. The configured storage design uses expiry and a separately scheduled cleanup. No service keys belong in the client or notebook.

See [submission assets](submission/) and [commit budget](COMMIT_PLAN.md). Production costs and willingness to pay are unknown. No paid service was started.
