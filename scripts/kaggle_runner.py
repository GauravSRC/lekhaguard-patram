import argparse
import sys
from pathlib import Path

from lekhaguard.experiment import STAGES, dispatch, load

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=STAGES, required=True)
    p.add_argument("--config", type=Path, required=True)
    args = p.parse_args()
    sys.exit(
        0 if dispatch(load(args.config), args.stage) in ("completed", "partial") else 1
    )
