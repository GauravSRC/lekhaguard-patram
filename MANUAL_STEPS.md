# Kaggle and release handoff

## Current return

The compact comparison, smoke, development and calibration have already passed. The executed notebook finished with `PROFILE = 'full'`, `RUN_LOCKED_TEST = False` and the separate policy confirmation off. The notebook exported a partial report by design. Read [the calibration results and limitations](docs/evaluation.md) before authorizing the test. The original 260-case replay is available without Kaggle through `python scripts/pilot.py`.

**If the same session and outputs are still available** and the owner authorizes the one-time held-out run, keep the evaluated SHA and all prediction settings unchanged. Keep `TEST_LABEL = 'initial'`, set `RUN_LOCKED_TEST = True` in section 1 and execute that section. Set `CONFIRM_FROZEN_POLICY = True` in section 11 and run sections 11–13. Preserve both returns separately. The original section 13 printed the paths below.

~~~text
/kaggle/working/outputs/lekhaguard-0efe7325ceb3cf92/exports/lekhaguard_evidence.zip
/kaggle/working/outputs/lekhaguard-0efe7325ceb3cf92/exports/lekhaguard_diagnostics.zip
~~~

If the working directory was lost, use the fresh path below. A public replay archive is insufficient to reconstruct the original Kaggle session. Never switch a previously exposed test to initial.

## Fresh GPU verification


1. Use the clean exported LekhaGuard-Patram-Kaggle.ipynb. Regenerate the same file from a clone using the command below. Keep the candidate pin even if the website changes.
2. In Kaggle enable Internet, free T4 hardware and the existing model-read HF_TOKEN secret. No dataset uploads. Use one of the two T4s. Run all sections with PROFILE = 'smoke', DECODING_MODE = 'lmfe-v1', PRECISION = 'nf4_fp16', MAX_NEW_TOKENS = 1024, PER_PAGE_ADDITIONAL_READS = 1 and MAX_GPU_MINUTES = 480. Leave RUN_LOCKED_TEST and CONFIRM_FROZEN_POLICY false.
3. Sections 4–8 preserve old files, select a matching run, check source, device and runtime, and prepare all 420 cases. Section 9 runs a 12-call comparison under a 720-second watchdog. Inspect the comparison and the private previews in diagnostics/probe/INVOCATION/reads. The same compact request runs with and without a constrained vocabulary. Correct counts are post-inference development matches. Plain questions use an exact ID match. Check the final suffixes privately if a sentence surrounds an ID.
4. Require a matching field on each of three development layouts, a blank without echoed IDs or invented values, then a three-call smoke. Two of supplier, ID, date and total must match on the invoice, including ID or total. The crop and CORD page must each yield a numeric candidate. The estimate is conditional on a passing smoke. Compare with remaining quota and deadline. Valid JSON alone is insufficient.
5. On failure, preserve sections 12 and 13 and the executed notebook before changing anything. Only if the same compact request has useful greedy output and constrained output fails, try DECODING_MODE = 'greedy-v1' in section 1, still in smoke mode, and rerun from section 1. It has a distinct fingerprint. If plain questions fail too, preserve that diagnostic and investigate integration. Do not tune using test data or keep retrying blindly.

~~~sh
python scripts/export_notebook.py --ref 75f1caf6b2abf62296ec1990f6f1fe634bf9379f
~~~

## Advance only after useful extraction

Keep the session and files. Change PROFILE to 'full' in section 1 and rerun from there. Completed matching comparison and smoke are reused. Keep both test switches false. Section 10 completes development and calibration. Read policy/locked_policy.json, calibration support by source, the negative-one cutoffs, developer failures and sections 12–13. Preserve this intermediate export separately. The benchmark ceiling is 1,296 calls before probe and fresh measurements. An interrupted call stays counted. Never delete a difficult case.

Once the policy is reviewed and frozen and the test is authorized, set RUN_LOCKED_TEST = True in section 1, execute section 1, then set CONFIRM_FROZEN_POLICY = True in section 11 and run sections 11–13 in the same session. If variables were lost but files remain, rerun from section 1 with the same identity. Reuse the original label for an exact interrupted resume. Any changed prediction setting after test exposure must be labeled 'retest'. Preserve the initial result. Review the lock before publication. A pilot cannot certify zero errors.

## Private return

Section 13 prints the exact run directory. Its usual path is /kaggle/working/outputs/lekhaguard-<first 16 characters of the fingerprint>/exports/. An isolated retry may add a suffix. Download lekhaguard_evidence.zip and lekhaguard_diagnostics.zip plus the executed notebook with outputs. Do not post the latter two publicly. Place each return in a new ignored .local/kaggle/incoming subdirectory. For the locked return use .local/kaggle/incoming/locked and the names below, or substitute actual download suffixes.

~~~sh
python scripts/check_incoming.py ".local/kaggle/incoming/locked/lekhaguard_evidence.zip" ".local/kaggle/incoming/locked/lekhaguard_diagnostics.zip" ".local/kaggle/incoming/locked/executed.ipynb"
python scripts/inspect_run.py ".local/kaggle/incoming/locked/lekhaguard_evidence.zip"
~~~

The first command checks archive bounds, receipts, overlap, fingerprints, notebook invocations and full replay when complete. The next command is for a complete locked evaluation only. It requires the original evaluated source, expected rendering hashes, all 2,100 paired rows and replayed decisions, counts and metrics.

~~~sh
python scripts/import_kaggle_results.py ".local/kaggle/incoming/locked/lekhaguard_evidence.zip" --repo-ref 75f1caf6b2abf62296ec1990f6f1fe634bf9379f --precision nf4_fp16
~~~

Then follow [deployment](docs/deployment.md), verify the production alias, record the review, regenerate the submission and inspect the rendered files. The owner handles the form and public video upload.
