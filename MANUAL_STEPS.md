# Owner actions and continuation

The [event page](https://www.hackerearth.com/community/challenges/hackathon/bharatgen-hackathon-2026/) showed 28 December 2026 at 18:29 UTC, 23:59 IST, when checked on 26 December. Verify the portal before submission. Nothing has been submitted.

## 1. Unblock Patram first

1. Sign in as gsrc at [BharatGen Patram1.5-7B](https://huggingface.co/bharatgenai/Patram1.5-7B). Review the gated conditions and complete the access form yourself if you agree. Confirm the signed-in account can download config.json at 02bef1fe7f87ee19288aacca852a7314567e3d96. If local access still fails, refresh the local login with hf auth login using read access to this gated repository. Never send a token in chat.
2. Tell Codex that the gate is open. The next engineering action is to inspect examples/inference_hf.py, examples/hf_examples.py, the processor, model, template, configuration and related imports. Record review at the exact revision. Implement and test load_reader in python/lekhaguard/patram.py behind the existing Reader protocol. Push a counted change, then use the reviewed code SHA. The current interface intentionally stops before loading weights. A token alone does not complete this step.

## 2. Run one controlled Kaggle experiment after review

1. Check remaining GPU quota in [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks) and account verification. Import notebooks/patram_kaggle.ipynb. Enable Internet and a free GPU, preferably a T4 for the first quantization feasibility check. Add HF_TOKEN in Add-ons → Secrets and grant access to this notebook only. Use a limited read token. Never use a Vercel, Supabase or GitHub key in Kaggle. [Kaggle kernel documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md).
2. Confirm REPO_URL and change REPO_REF to the full reviewed adapter SHA. Keep the pinned model SHA. Choose smoke, 1024 new tokens, one additional read per page, seed 20261226, 480 minutes or a lower remaining allowance. Keep EXTRA_DATASETS empty. Confirm nf4_fp16 is supported by the reviewed loader before trying it. If unsupported, stop and record a new identity for any different precision. Verify the measured CUDA operation, VRAM, two parsed page reads and crop in reports/smoke.json. No unsupported fallback.
3. If the estimate fits the available quota, change PROFILE to full in the same notebook session. Rerun configuration and stages with matching identity. Review development failures, then the locked policy. For the first final test only, set RUN_LOCKED_TEST and the separate CONFIRM_FROZEN_POLICY switch. Use TEST_LABEL = 'retest' and a separate output location for later experiments after test exposure. Avoid Save & Run All causing a duplicate GPU session.
4. Run report and export even if partial. Download /kaggle/working/outputs/lekhaguard/exports/lekhaguard_evidence.zip before the session ends. Keep private raw journals in that session or authorized private storage. Provide the evidence ZIP and exact code SHA to Codex for validated import, scoring, document regeneration and verification. A new master prompt is unnecessary.

## 3. Live service only if resources are available

The connected Supabase account listed two active projects, one inactive and no matching project. Provide a dedicated Free project only if a slot is available. Do not pause, modify or upgrade unrelated projects. The site is already deployed with uploads disabled. Follow [deployment steps](docs/deployment.md) for the private migration, Auth, retention schedule, scoped secrets, eligible ZeroGPU Space and two-user hosted tests. Enable Vercel production variables only after successful validation. Direct native Space access can be offered separately when verified.

## 4. Customer check and submission

If available, invite one or two bookkeepers to use only the fictional examples. Use [this short form](submission/feedback.md), with consent. No messages have been sent. Keep any responses anonymous. Review the [entry text](submission/hackerearth_fields.md). Replace the silent fixture clip with a real narrated demonstration including a measured failure and published video URL. Upload the two-page write-up, pitch, source and authorized evidence, then submit through the owner’s HackerEarth account before the deadline.
