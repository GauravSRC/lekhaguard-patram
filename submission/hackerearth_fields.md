# HackerEarth entry worksheet

**Title**

LekhaGuard — Evidence-first purchase-document review

**Theme**

Track 3 · Zero silent errors

**Description**

LekhaGuard helps a bookkeeper compare a purchase bill with proposed fields, resolve ambiguity and export a reviewed CSV or JSON record. The experiment asks whether a limited number of contextual Patram re-reads improves accepted correctness at useful coverage. A shared Python policy, fictional invoice stress set and CORD receipt split are prepared. The web demo currently uses clearly identified engineering fixtures. Patram access is pending, so no model results or production inference are claimed.

**Workspace and evaluation**

[Public fixture walkthrough](https://lekhaguard-patram.vercel.app/demo) · [Evaluation](https://lekhaguard-patram.vercel.app/evaluation)

**Public repository and recording**

[Source](https://github.com/GauravSRC/lekhaguard-patram) · [Silent fixture screen capture](https://github.com/GauravSRC/lekhaguard-patram/blob/main/submission/fixture-walkthrough.mp4)

**Final video URL**

Pending a real narrated submission video and owner-approved public URL.

**Run instructions**

From apps/web run npm ci, npm run build and npm start. After gated review, import notebooks/patram_kaggle.ipynb on Kaggle. Pin the reviewed commit, grant the notebook access to HF_TOKEN and run smoke before full. The fresh command is python scripts/evaluate.py --mode fresh --config configs/eval_frozen.yaml. Authorize the locked test separately. See README.md for replay.

**Submission status**

This is an engineering preview. A real Patram evaluation and observed failure are outstanding. Upload writeup.pdf and pitch.pdf in their respective portal fields. Verify the final checklist at [HackerEarth](https://www.hackerearth.com/community/challenges/hackathon/bharatgen-hackathon-2026/). No portal submission has been made.
