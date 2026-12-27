import argparse
import json
import sys
import uuid
from pathlib import Path

import yaml
from lekhaguard.contracts import Result
from lekhaguard.runtime import signature
from lekhaguard.experiment import (
    DEFAULT,
    STAGES,
    dispatch,
    fingerprint,
    git_sha,
    load,
    report,
    stable,
)


def replay(root):
    cfg = load(root / "experiment.json")
    rows = [
        json.loads(line)
        for line in (root / "predictions.jsonl").read_text(encoding="utf8").splitlines()
    ]
    plan = load(root / "splits.json")
    manifest = load(root / "manifest.json")
    if (
        fingerprint(cfg) != manifest["experiment_fingerprint"]
        or stable(plan) != manifest["plan_hash"]
        or stable(rows) != manifest["predictions_hash"]
    ):
        raise ValueError("Evidence changed")
    for r in rows:
        if Result.model_validate(r["result"]).provenance.origin != "recorded":
            raise ValueError("Real recordings only")
    stats = report(
        root / "replay",
        plan,
        rows,
        dict(
            **cfg,
            test_label=manifest["test"],
            physical_calls=manifest.get("physical_calls"),
            interrupted=manifest.get("interrupted", {}),
        ),
    )

    if stats != load(root / "reports/metrics.json"):
        raise ValueError("Replay differs from saved metrics")
    print("Deterministic scoring agrees with the archive.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["fresh", "replay"])
    ap.add_argument("--config", type=Path, default=Path("configs/eval_frozen.yaml"))
    ap.add_argument("--run-dir", type=Path)
    args = ap.parse_args()
    if args.mode == "replay":
        replay(args.run_dir)
    else:
        c = {
            **DEFAULT,
            **yaml.safe_load(args.config.read_text()),
            "repo_ref": git_sha(),
            "runtime": signature(),
        }
        authorized = c.pop("run_locked_test", False)
        label = c.pop("test_label", "initial")
        c["experiment_fingerprint"] = fingerprint(c)
        blocked = False
        for stage in STAGES:
            if (blocked or c["profile"] == "smoke") and stage in {
                "develop",
                "calibrate",
                "test",
            }:
                continue
            if blocked and stage in ("prepare", "probe", "smoke"):
                continue
            if stage == "test" and not authorized:
                print("Locked test disabled")
                continue
            c["execution"] = dict(
                stage=stage,
                invocation_id=uuid.uuid4().hex,
                run_locked_test=authorized,
                test_label=label,
            )
            state = dispatch(c, stage)
            if state != "completed" and stage not in ("report", "export"):
                blocked = True
        if blocked:
            sys.exit(1)
