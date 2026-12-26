"""Real preflight. CPU hosts check authorization only."""

import sys
from pathlib import Path

from lekhaguard.patram import Unavailable, access

try:
    access()
    if not Path("/kaggle/working").is_dir():
        raise Unavailable(
            "Authorized. Run notebook preflight and smoke on Kaggle for CUDA and two pages."
        )
    import uuid

    from lekhaguard.experiment import dispatch, load

    cfg = load(Path("/kaggle/working/outputs/lekhaguard/resolved_config.json"))
    for stage in ("preflight", "prepare", "smoke"):
        cfg["execution"].update(stage=stage, invocation_id=uuid.uuid4().hex)
        if dispatch(cfg, stage) != "completed":
            sys.exit(1)
except Unavailable as e:
    sys.exit("Unavailable: " + str(e))
