# Release status · 27 December 2026

The [workspace](https://lekhaguard-patram.vercel.app/demo) supports review of recorded Patram output. The [results](https://lekhaguard-patram.vercel.app/evaluation) cover development and calibration. **The held-out evaluation is incomplete.** This release makes no claim of generalization, live inference or customer time savings.

| Component | Evidence |
| --- | --- |
| Earlier d9a6e67 smoke | Four responses failed structured validation. |
| Earlier 36f4c52 smoke | Three responses parsed, all 11 observations unclear. Retained for comparison. |
| GPU implementation 75f1caf | Constrained compact reader passed the controlled probe and smoke on Kaggle. |
| Frozen run 0efe7325ceb3cf92 | 160 development and 100 calibration cases attempted. 258 completed without any read errors. The policy is locked. |
| Invoices | The reader matches values, but missing role evidence keeps automatic acceptance disabled after calibration. |
| Receipts | On development receipts adaptive rereading outperformed uniform repetition on calls and correct acceptances. Checks alone performed better on both. |
| CPU verification | 776 recorded calls reconstruct 1,300 paired rows and reproduce the calibration lock, metrics and public examples. |
| Deployment 941e2a3 | Production alias verified on desktop and mobile. The frontend shows three genuine development examples, the earlier failure and labeled fixtures. |
| Hosted backend | No verified native Space or hosted database and storage path. Live input remains disabled. |
| Submission | Narrated MP4, captions, thumbnail, editable PowerPoint, pitch PDF, brief, form text and public ZIPs prepared for owner review. |

The evaluated implementation SHA is `75f1caf6b2abf62296ec1990f6f1fe634bf9379f`. The tested review and deployment SHA is `941e2a3ce7c6e144bad8b10108660a1c2aaf4cc1`. [CI for that source](https://github.com/GauravSRC/lekhaguard-patram/actions/runs/52129055904) passed. [CI for the packaged pilot](https://github.com/GauravSRC/lekhaguard-patram/actions/runs/52130677556) also passed. The [verification record](submission/checks.json) identifies the artifacts and their hashes.

[Continue the one-time test](MANUAL_STEPS.md) only with authorization. Preserve the initial lock. A later test result belongs in a newly verified release. The owner will upload the video and submit the competition form.
