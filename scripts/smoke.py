"""Run a fresh development-only smoke on a compatible CUDA host."""

import sys
import uuid
from pathlib import Path

from lekhaguard.experiment import DEFAULT, dispatch, fingerprint, git_sha
from lekhaguard.runtime import signature

if __name__ == "__main__":
    c = dict(DEFAULT, repo_ref=git_sha(), runtime=signature(), profile="smoke")
    c["experiment_fingerprint"] = fingerprint(c)
    c.update(
        output_dir=str(Path("outputs") / c["experiment_fingerprint"]),
        cache_dir="outputs/cache",
    )
    failed = False
    for stage in ("preflight", "prepare", "probe", "smoke", "report", "export"):
        if failed and stage in ("prepare", "probe", "smoke"):
            continue
        c["execution"] = dict(
            stage=stage, invocation_id=uuid.uuid4().hex, run_locked_test=False
        )
        if dispatch(c, stage) != "completed" and stage not in ("report", "export"):
            failed = True
    sys.exit(int(failed))
