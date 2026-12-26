# LekhaGuard

Evidence-first purchase-document review for small wholesalers. Track 3, Zero silent errors, [Patram Innovision](https://bharatgen.hackerearth.com/).

**[Try the fixture workspace](https://lekhaguard-patram.vercel.app/demo)** · [Evaluation](https://lekhaguard-patram.vercel.app/evaluation) · [Silent browser capture](submission/fixture-walkthrough.mp4) · [Status](PROJECT_STATUS.md) · [Owner steps](MANUAL_STEPS.md)

A bookkeeper comparing a purchase bill with a proposed record can inspect the supplier, invoice ID, issue date and printed total, check amounts, and approve a reviewed export. In the default example INR 17,000 is cash tendered. The printed grand total is INR 16,520. Choose **Review value**, select 16520.00, record why, save and export. The other examples show a clean bill and an obscured identifier. The highlighted regions are part of the illustrative fixture.

**Model results are not measured.** Gated Patram files returned HTTP 403. Public examples contain hand-authored engineering fixtures. Live uploads are disabled. There is no substitute OCR, generated model answer or automatic accuracy credit for reviewer edits.

![Real browser capture of the flagged engineering example](submission/screenshots/flagged.png)

## What is being tested

Can a targeted contextual re-read reduce accepted errors at a useful automation rate under the same maximum call budget? Compare one pass, validation rules, uniform whole-page repetition, adaptive bands and a calibration-selected rule cut. The source image controls the answer. The extraction and printed arithmetic checks are separate. A repeated answer can repeat a mistake.

| Evidence | Development | Calibration | Test |
| --- | ---: | ---: | ---: |
| Fictional invoice sources | 60 | 30 | 30 |
| Paired stress variants | 60 | 30 | 30 |
| CORD v2 receipts | 40 | 40 | 100 |

All 420 inputs were prepared on CPU. No inference was attempted on them. Four selected CORD receipts lack both scored annotations. Unannotated fields are unscored. Thirty target test sources from three held-out layouts are a small pilot. No customer data, Hindi-document accuracy, handwritten coverage or savings claim. [Protocol and limitations](docs/evaluation.md) · [Data and attribution](docs/data_card.md) · [Model gate](docs/model_card.md) · [Prior work](docs/related_work.md) · [Licences](docs/licenses.md).

## Run the review app

Use Node 22 and Python 3.12. The fixture journey needs no account or environment variables.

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
python -m pytest -q
python -m playwright install chromium
python scripts/browser.py --base http://localhost:3000
python scripts/smoke.py
~~~

The real-provider smoke command deliberately exits nonzero if access, source review or Kaggle is unavailable. CPU tests include a labeled fake reader confined to temporary test directories. PGlite runs the migration against two simulated auth identities. The web app was also exercised against the deployed fixture site.

To regenerate the public inputs with Internet access and several GB of free temporary storage, run

~~~sh
python -c "from pathlib import Path; from lekhaguard.data import prepare; print(len(prepare(Path('outputs/cpu'),Path('.local'),20261226)))"
~~~

## Kaggle and reproduction

Read [MANUAL_STEPS.md](MANUAL_STEPS.md) before allocating compute. The [notebook](notebooks/patram_kaggle.ipynb) adapts the owner's original dispatcher. The current SHA pins the disabled reader interface. After the authorized source review, pin the exact new adapter commit. Use Kaggle Secrets for HF_TOKEN, Internet on, GPU on, smoke first. Keep batch size one. Requested nf4_fp16 is experimental. Do not assume device compatibility. Leave both locked-test switches off during development. Keep the first locked test immutable.

~~~sh
python scripts/kaggle_runner.py --stage preflight --config /kaggle/working/outputs/lekhaguard/resolved_config.json
python scripts/evaluate.py --mode fresh --config configs/eval_frozen.yaml
python scripts/evaluate.py --mode replay --run-dir PATH
python scripts/import_kaggle_results.py PATH_TO_ZIP --repo-ref FULL_REVIEWED_SHA --precision nf4_fp16
~~~

The dispatcher expects a new invocation ID per stage. Prefer notebook controls, which set stage and ID automatically. Fresh runs require Kaggle. Replay verifies saved predictions and recomputes scores independently of inference. A partial run reports planned and attempted counts. Compare only matched scope. Neither fixtures nor corrections enter metrics. The import command checks the owner's real archive and refreshes the public report input. Rebuild, verify, then rerender documents with python scripts/submission.py. Create source and metadata archives with python scripts/package.py.

## Architecture and privacy

- apps/web is Next.js, TypeScript, Tailwind and Motion. packages/contracts holds generated v1 schemas.
- python/lekhaguard shares pixel-only rendering, Pydantic validation, checks, crop selection, rule ranking, scoring and experiment locks between Kaggle and the proposed Space.
- The optional backend uses authenticated private Supabase storage and a Gradio Space. The file goes straight to storage. An opaque ticket starts a bounded job and the browser polls its own protected record. See [deployment guide](docs/deployment.md) and .env.example. The hosted backend is unverified.
- Accept only fictional or authorized public material. Never upload real identity, bank or medical records. PDF, PNG and JPEG are limited to 10 MB and five pages. The configured storage design uses expiry and a separately scheduled cleanup. No service keys belong in the client or notebook.

See [submission assets](submission/) and [commit budget](COMMIT_PLAN.md). Production costs and willingness to pay are unknown. No paid service was started.
