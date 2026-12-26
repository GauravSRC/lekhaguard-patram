"""Accept only owner-supplied, reviewed Kaggle output. Never extract an archive into the site."""

import argparse
import json
import re
import subprocess
import tempfile
import zipfile
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from lekhaguard.contracts import CORD, CORD_REV, MODEL, REV, Result
from lekhaguard.data import invoice
from lekhaguard.experiment import (
    DEFAULT,
    ROOT,
    load,
    policy_lock,
    provenance,
    save,
    stable,
    validate,
)
from lekhaguard.policy import decide
from lekhaguard.score import ARMS, metrics, report


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inspect_zip(z):
    names = set()
    total = 0
    for info in z.infolist():
        name = info.filename
        require(
            info.orig_filename == name
            and (
                "/" not in name
                or name.split("/")[0] in {"stage_status", "policy", "reports", "demo"}
            ),
            "Unexpected member path",
        )
        total += info.file_size
        require(
            re.fullmatch(
                r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(json|jsonl|csv|md|png)", name
            )
            and name.lower() not in names
            and not info.flag_bits & 1
            and (info.external_attr >> 16) & 0o170000 != 0o120000,
            "Unsafe ZIP member",
        )
        require(
            total < 300_000_000 and len(names) < 120 and info.file_size < 220_000_000,
            "Excessive bundle size",
        )
        names.add(name.lower())


def verify(path, ref, precision):
    with zipfile.ZipFile(path) as z:
        inspect_zip(z)

        def get(name):
            return json.loads(z.read(name))

        c = get("experiment.json")
        require(
            c["repo_ref"] == ref and c["precision"] == precision,
            "Commit or precision mismatch",
        )
        cfg = validate(
            {
                **DEFAULT,
                **c,
                "execution": {
                    "stage": "report",
                    "invocation_id": "import",
                    "run_locked_test": False,
                },
            },
            "report",
        )
        manifest = get("manifest.json")
        plan = get("splits.json")
        rows = [json.loads(line) for line in z.read("predictions.jsonl").splitlines()]
        require(
            all(
                manifest.get(k) == v
                for k, v in dict(
                    schema_version=1,
                    experiment_fingerprint=cfg.experiment_fingerprint,
                    repo_ref=ref,
                    precision=precision,
                    model=MODEL,
                    revision=REV,
                    dataset=CORD,
                    dataset_revision=CORD_REV,
                    plan_hash=stable(plan),
                    predictions_hash=stable(rows),
                ).items()
            ),
            "Manifest mismatch",
        )
        expected = load(ROOT / "configs/expected_splits.json")
        require(len(plan) == len(expected) == 420, "Wrong split count")
        for a, b in zip(plan, expected):
            require(
                a == {**b, "images": a["images"]}
                and len(a["images"]) == len(b["images"])
                and all(re.fullmatch("[0-9a-f]{64}", d) for d in a["images"]),
                "Split identity or label mismatch",
            )
        index = {x["id"]: x for x in plan}
        seen = set()
        for row in rows:
            case = index[row["id"]]
            arm = row["arm"]
            require(
                (row["id"], arm) not in seen and arm in ARMS, "Duplicate or invalid arm"
            )
            seen.add((row["id"], arm))
            result = Result.model_validate(row["result"])
            require(
                result.input_sha256 == stable(case["images"])
                and result.domain == case["domain"],
                "Input mismatch",
            )
            threshold = (
                manifest["policy"]["thresholds"][case["domain"]][arm]
                if case["split"] == "test"
                else 99
            )
            p = provenance(cfg, arm, threshold)
            require(
                result.provenance == p
                and result
                == decide(result.input_sha256, result.domain, result.reads, p),
                "Unapproved decisions",
            )
            require(
                row["failed"] == any(bool(r.error) for r in result.reads),
                "Failure mismatch",
            )
            require(
                len(case["images"])
                <= len(result.reads)
                <= len(case["images"]) * (1 + cfg.per_page_additional_reads),
                "Call budget",
            )
        require(
            len({uid for uid, arm in seen}) * len(ARMS) == len(rows),
            "Incomplete paired arms",
        )
        if any(index[r["id"]]["split"] == "test" for r in rows):
            lock = get("policy/locked_policy.json")
            require(
                manifest["test"] in ("initial", "retest")
                and get("test_lock.json")
                == {"label": manifest["test"], "lock": stable(lock)}
                and lock == manifest["policy"] == policy_lock(plan, rows, cfg),
                "Invalid test lock",
            )
        stats = metrics(plan, rows)
        require(
            stats == get("reports/metrics.json"),
            "Metrics disagree with deterministic replay",
        )
        smoke = get("reports/smoke.json")
        require(
            smoke.get("success") is True
            and smoke["run_id"] == cfg.experiment_fingerprint
            and len(smoke["examples"]) == 2
            and any(r["crop"] for x in smoke["examples"] for r in x["reads"]),
            "Successful model smoke required",
        )
    return cfg, manifest, plan, rows, stats


def publish(path, ref, precision):
    require(
        subprocess.check_output(
            ["git", "rev-parse", ref + "^{commit}"], text=True
        ).strip()
        == ref,
        "Unknown Git commit",
    )
    cfg, m, plan, rows, stats = verify(path, ref, precision)
    require(rows, "No recorded evidence")
    web = ROOT / "apps/web"
    target = web / "public/evidence"
    generated = web / "app/generated/reports.json"
    current = load(generated)["manifest"]
    if (
        current
        and current["test"] == "initial"
        and m["experiment_fingerprint"] != current["experiment_fingerprint"]
    ):
        require(m["test"] == "retest", "Retest label required")
    recordings = []
    by_id = {r["id"]: r for r in rows if r["arm"] == "B3" and not r["failed"]}
    target.mkdir(exist_ok=True, parents=True)
    eligible = [
        c for c in plan if c["domain"] == "invoice" and c["split"] == "development"
    ][:3]
    for case in eligible:
        if (
            case["id"] not in by_id
            or case["domain"] != "invoice"
            or case["split"] != "development"
            or len(recordings) >= 3
        ):
            continue
        images = []
        for i, digest in enumerate(case["images"]):
            im = invoice(
                case["layout"],
                int(case["source"][-1]),
                cfg.seed,
                case["stress"],
                i == 1,
            )[0]
            from PIL import Image

            name = digest + ".png"
            with zipfile.ZipFile(path) as archive:
                raw = archive.read("demo/" + name)
            require(sha256(raw).hexdigest() == digest, "Demo input hash mismatch")
            with Image.open(BytesIO(raw), formats=["PNG"]) as decoded:
                require(
                    decoded.size == im.size
                    and decoded.mode == im.mode
                    and decoded.tobytes() == im.tobytes(),
                    "Synthetic pixels differ",
                )
            # Re-encode to strip metadata.
            im.save(target / name, "PNG")
            images.append("/evidence/" + name)
        recordings.append(
            dict(
                id=case["id"],
                title="Sample " + str(len(recordings) + 1),
                subtitle="Recorded Patram · synthetic",
                result=by_id[case["id"]]["result"],
                images=images,
            )
        )
    public = {
        k: m[k]
        for k in (
            "schema_version",
            "repo_ref",
            "precision",
            "test",
            "plan_hash",
            "predictions_hash",
            "experiment_fingerprint",
            "model",
            "revision",
            "dataset",
            "dataset_revision",
            "scope",
            "shared_first",
            "physical_calls",
            "interrupted",
        )
    }
    public["fresh_ms"] = [x["fresh_ms"] for x in m["latency"]["examples"]]
    public["thresholds"] = m["policy"]["thresholds"] if m["policy"] else None
    with tempfile.TemporaryDirectory() as tmp:
        report(Path(tmp), plan, rows, cfg.model_dump())
        for p in (Path(tmp) / "reports").glob("*.png"):
            (target / p.name).write_bytes(p.read_bytes())
    save(target / "manifest.json", public)
    save(
        target / (cfg.experiment_fingerprint + ".json"), dict(manifest=public, **stats)
    )
    save(generated, dict(manifest=public, recordings=recordings, **stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip", type=Path)
    parser.add_argument("--repo-ref", required=True)
    parser.add_argument(
        "--precision", required=True, choices=["nf4_fp16", "bf16", "fp16"]
    )
    args = parser.parse_args()
    require(re.fullmatch("[0-9a-f]{40}", args.repo_ref), "Expected full SHA")
    publish(args.zip, args.repo_ref, args.precision)
