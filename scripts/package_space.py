"""Build an isolated native Space directory from a verified locked evaluation."""

from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile
from hashlib import sha256

from import_kaggle_results import verify, require
from lekhaguard.experiment import ROOT, stable


def package(bundle, ref):
    require(
        len(ref) == 40 and all(c in "0123456789abcdef" for c in ref),
        "Expected full commit",
    )
    require(
        not subprocess.check_output(
            [
                "git",
                "diff",
                "--name-only",
                ref,
                "--",
                "python/lekhaguard",
                "configs",
                "requirements/kaggle.txt",
            ],
            cwd=ROOT,
        ),
        "Runtime differs from evaluated code",
    )
    cfg, m, *_ = verify(bundle, ref, "nf4_fp16")
    lock = m["policy"]
    require(
        lock["run"] == cfg.experiment_fingerprint
        and lock["policy"]["arm"] == "B4"
        and cfg.decoding_mode
        == lock["policy"]["decoding_mode"]
        == lock["decoding_mode"],
        "No validated lock",
    )
    (ROOT / ".local").mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="native-", dir=ROOT / ".local"))
    for name in ("app.py", "README.md", "requirements.txt"):
        shutil.copyfile(ROOT / "spaces/patram" / name, dest / name)
    (dest / "lekhaguard").mkdir()
    for module in (
        "__init__",
        "contracts",
        "diagnostics",
        "ingest",
        "patram",
        "policy",
        "runtime",
        "wire",
    ):
        rel = f"python/lekhaguard/{module}.py"
        (dest / "lekhaguard" / (module + ".py")).write_bytes(
            subprocess.check_output(["git", "show", ref + ":" + rel], cwd=ROOT)
        )
    (dest / "locked_policy.json").write_text(json.dumps(lock), encoding="utf8")
    (dest / "deployment.json").write_text(
        json.dumps(
            dict(
                evaluated_ref=ref,
                decoding_mode=cfg.decoding_mode,
                lock_hash=stable(lock),
                runtime_files={
                    f.name: sha256(f.read_bytes()).hexdigest()
                    for f in (dest / "lekhaguard").glob("*.py")
                },
                release=subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
                ).strip(),
            )
        ),
        encoding="utf8",
    )
    print(dest)
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("bundle", type=Path)
    ap.add_argument("--repo-ref", required=True)
    args = ap.parse_args()
    package(args.bundle, args.repo_ref)
