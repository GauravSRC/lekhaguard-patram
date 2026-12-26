import argparse
import sys
from pathlib import Path

# Editable installs can survive a notebook retry. Resolve from this script only.
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "python"))
from lekhaguard.experiment import STAGES, dispatch, load, ROOT

if ROOT != root or any(
    not Path(m.__file__).resolve().is_relative_to(root / "python" / "lekhaguard")
    for name, m in sys.modules.items()
    if name == "lekhaguard" or name.startswith("lekhaguard.")
):
    raise RuntimeError("Stage imported a stale checkout")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=STAGES, required=True)
    p.add_argument("--config", type=Path, required=True)
    args = p.parse_args()
    sys.exit(
        0 if dispatch(load(args.config), args.stage) in ("completed", "partial") else 1
    )
