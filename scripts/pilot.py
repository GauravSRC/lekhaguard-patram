"""Verify the pre-test return and replay its paired arms without a GPU or receipt images."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from import_kaggle_results import (
    PILOT_REF,
    PILOT_SHA256,
    check_pairs,
    require,
    site_rows,
    verify_pilot,
    write_site,
)
from lekhaguard.contracts import Read
from lekhaguard.data import load, save, stable
from lekhaguard.experiment import (
    DEFAULT,
    ROOT,
    physical,
    policy_lock,
    provenance,
    validate,
)
from lekhaguard.policy import decide
from lekhaguard.score import ARMS, metrics

DEST = ROOT / "evidence"
PREDICTIONS = "3f6a39a3a05704e8fbefa305c666c0bdf7598074991e94069c160179b295c374"
RUN = "0efe7325ceb3cf92356857ade14c1a735fbc80ade587862837b9b4e571fb14c8"


def build(path):
    cfg, m, plan, rows, stats = verify_pilot(path)
    require(
        m["predictions_hash"] == PREDICTIONS and cfg.experiment_fingerprint == RUN,
        "Unexpected return",
    )
    with ZipFile(path) as z:
        experiment = json.loads(z.read("experiment.json"))
        probe = json.loads(z.read("reports/probe.json"))
        lock = json.loads(z.read("policy/locked_policy.json"))
    # Store each physical attempt just once. No raw suffixes, pages from CORD, or diagnostics.
    entries = {}
    for row in rows:
        arm = row["arm"]
        if arm in ("B0", "B2", "B3"):
            entries.setdefault(row["id"], {})[arm] = [
                r
                for r in row["result"]["reads"]
                if arm == "B0" or r["region"] != "page"
            ]
    require(
        sum(len(a) for entry in entries.values() for a in entry.values())
        == m["physical_calls"],
        "Lost calls",
    )
    save(
        DEST / "pilot.json",
        {
            "source_archive": PILOT_SHA256,
            "experiment": experiment,
            "policy_lock": lock,
            "attempts": m["physical_cost"],
            "metric_digest": stable(stats),
            "predictions_hash": PREDICTIONS,
            "scope": "Development and calibration only. No held-out data was evaluated.",
            "comparison": probe,
            "smoke_invocation": m["latency"]["invocation_id"],
        },
    )
    (DEST / "calls.jsonl").write_text(
        "".join(
            json.dumps(dict(id=uid, **entry), ensure_ascii=False, separators=(",", ":"))
            + "\n"
            for uid, entry in entries.items()
        ),
        encoding="utf-8",
        newline="\n",
    )
    write_site(cfg, m, plan, rows, stats, path)
    replay()


def replay():
    proof = load(DEST / "pilot.json")
    cfg = validate(
        {
            **DEFAULT,
            **proof["experiment"],
            "execution": {
                "stage": "report",
                "invocation_id": "pilot-replay",
                "run_locked_test": False,
            },
        },
        "report",
    )
    require(
        cfg.repo_ref == PILOT_REF
        and cfg.experiment_fingerprint == RUN
        and proof["source_archive"] == PILOT_SHA256,
        "Wrong identity",
    )
    render = load(ROOT / "configs/kaggle_image_hashes.json")
    plan = load(ROOT / "configs/expected_splits.json")
    for case in plan:
        case["images"] = render["images"][case["id"]]
    require(stable(plan) == render["plan_hash"], "Wrong plan")
    cohort = [c for c in plan if c["split"] != "test"]
    lines = (DEST / "calls.jsonl").read_text(encoding="utf8").splitlines()
    require(len(lines) == len(cohort) == 260, "Incomplete development or calibration")
    rows = []
    for c, line in zip(cohort, lines):
        entry = json.loads(line)
        require(
            entry["id"] == c["id"] and set(entry) == {"id", "B0", "B2", "B3"},
            "Missing or stale case",
        )
        for arm in ARMS:
            extra = (
                entry["B2"]
                if arm == "B2"
                else entry["B3"]
                if arm in ("B3", "B4")
                else []
            )
            seq = sorted(entry["B0"] + extra, key=lambda r: r["page"])
            calls = [Read.model_validate(r) for r in seq]
            res = decide(stable(c["images"]), c["domain"], calls, provenance(cfg, arm))
            rows.append(
                {
                    "id": c["id"],
                    "arm": arm,
                    "failed": any(bool(r.error) for r in calls),
                    "result": res.model_dump(),
                }
            )
    require(
        stable(rows) == proof["predictions_hash"] == PREDICTIONS,
        "Decision replay differed",
    )
    check_pairs(cohort, rows, cfg)
    require(physical(rows) == proof["attempts"], "Cost mismatch")
    require(
        policy_lock(plan, rows, cfg) == proof["policy_lock"], "Calibration mismatch"
    )
    stats = metrics(plan, rows)
    require(stable(stats) == proof["metric_digest"], "Scoring mismatch")
    site = ROOT / "apps/web/app/generated/reports.json"
    if site.exists() and (load(site).get("manifest") or {}).get("test") == "unrun":
        published = load(site)
        require(
            all(published[k] == v for k, v in site_rows(stats).items())
            and stable(
                {
                    k: v
                    for k, v in load(
                        ROOT / "apps/web/public/evidence" / (RUN + ".json")
                    ).items()
                    if k != "manifest"
                }
            )
            == proof["metric_digest"],
            "Published metrics changed",
        )
        for demo in published["recordings"]:
            actual = next(r for r in rows if r["id"] == demo["id"] and r["arm"] == "B3")
            require(demo["result"] == actual["result"], "Different displayed result")
            for image in demo["images"]:
                file = ROOT / "apps/web/public/evidence" / Path(image).name
                require(
                    file.stem == sha256(file.read_bytes()).hexdigest()
                    and file.stem in render["images"][demo["id"]],
                    "Wrong demonstration image",
                )
    print(
        "PASS | 260/420 cases | 1300 paired rows | 776 calls | policy and scores reproduced | no held-out test"
    )
    for r in stats["slices"]:
        if r["slice"] == "all" and r["attempted"]:
            print(
                r["domain"],
                r["split"],
                r["arm"],
                f"{r['correct']}/{r['accept']} correct/accepted",
                r["calls"],
                "logical reads",
            )
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--prepare", type=Path)
    args = cli.parse_args()
    if args.prepare:
        build(args.prepare)
    else:
        replay()
