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

from lekhaguard import probe
from lekhaguard.contracts import CORD, CORD_REV, KEYS, MODEL, REV, Result
from lekhaguard.data import invoice
from lekhaguard.experiment import (
    DEFAULT,
    ROOT,
    load,
    physical,
    policy_lock,
    provenance,
    save,
    stable,
    validate,
)
from lekhaguard.policy import decide
from lekhaguard.score import ARMS, metrics, report
from lekhaguard.smoke import check as smoke_check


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
                or name.split("/")[0]
                in {"stage_status", "policy", "reports", "demo", "attempts"}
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


def receipt(z):
    doc = json.loads(z.read("receipt.json"))
    require(
        doc["schema_version"] == 2
        and doc["files"]
        == {
            name: sha256(z.read(name)).hexdigest()
            for name in z.namelist()
            if name != "receipt.json"
        },
        "Archive receipt mismatch",
    )
    require(
        doc["export"] == json.loads(z.read("stage_status/export.json")),
        "Incorrect export invocation",
    )


def check_pairs(plan, rows, cfg):
    by_id = {(r["id"], r["arm"]): r["result"]["reads"] for r in rows}
    for case in plan:
        uid = case["id"]
        arms = [by_id[uid, a] for a in ARMS]
        first, checked, uniform, adaptive, locked = arms
        require(first == checked and adaptive == locked, "Inconsistent shared reads")
        pages = list(range(1, len(case["images"]) + 1))
        require([r["page"] for r in first] == pages, "Missing source page")
        for seq in (uniform, adaptive):
            require(
                [r for r in seq if r["region"] == "page"] == first,
                "Different first pass",
            )
            require(all(r["page"] in pages for r in seq), "Unknown page")
            for page in pages:
                calls = [r for r in seq if r["page"] == page]
                size = calls[0]["page_size"]
                require(
                    1 <= len(calls) <= 1 + cfg.per_page_additional_reads, "Per-page cap"
                )
                if seq is uniform:
                    require(
                        len(calls) == 1 + cfg.per_page_additional_reads
                        and all(x["region"] == "uniform" for x in calls[1:]),
                        "Uniform baseline mismatch",
                    )
                else:
                    require(
                        len(calls) <= 2
                        and all(
                            x["region"] in ("margin_trim", "full_fallback")
                            for x in calls[1:]
                        ),
                        "Invalid reread mode",
                    )
                for r in calls:
                    require(
                        size == r["page_size"] and len(size) == 2, "Page size mismatch"
                    )
                    w, h = size
                    x, y, right, bottom = r["crop"] or [0, 0, w, h]
                    require(
                        0 <= x < right <= w
                        and 0 <= y < bottom <= h
                        and r["pixels"] == (right - x) * (bottom - y)
                        and bool(r["crop"]) == (r["region"] == "margin_trim"),
                        "Crop geometry mismatch",
                    )
                    require(
                        bool(r["error"]) != bool(r["answer"]),
                        "Read outcome missing or ambiguous",
                    )
                    targets = r["targets"]
                    require(
                        targets
                        and len(targets) == len(set(targets))
                        and set(targets) <= set(KEYS[case["domain"]]),
                        "Unexpected targets",
                    )
                    if r["answer"]:
                        require(
                            set(r["answer"]["fields"]) == set(targets)
                            and r["input_tokens"] > 0
                            and 0 < r["output_tokens"] <= cfg.max_new_tokens,
                            "Missing read evidence",
                        )


def verify(path, ref, precision):
    """The publication and Space contract always requires a locked final test."""
    return _verify_run(path, ref, precision, pilot=False)


PILOT_SHA256 = "0b8735ed75d0afddf07cf969203df48b4007a79b86ae398aa9a61ad7d89a9629"
PILOT_REF = "75f1caf6b2abf62296ec1990f6f1fe634bf9379f"


def verify_pilot(path):
    """Separate audit of the reviewed pre-test archive. Cannot authorize serving."""
    return _verify_run(path, PILOT_REF, "nf4_fp16", pilot=True)


def _verify_run(path, ref, precision, *, pilot):
    if pilot:
        require(
            path.stat().st_size == 660059
            and sha256(path.read_bytes()).hexdigest() == PILOT_SHA256,
            "Only the reviewed development and calibration return is eligible",
        )

    with zipfile.ZipFile(path) as z:
        inspect_zip(z)

        def get(name):
            return json.loads(z.read(name))

        c = get("experiment.json")
        require(
            c.get("schema_version") == 2 and "receipt.json" in z.namelist(),
            "Diagnostic or legacy bundle cannot be published",
        )
        receipt(z)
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
        require(
            (("test_lock.json" in z.namelist()) == (not pilot))
            and "policy/locked_policy.json" in z.namelist(),
            "A diagnostic or incomplete run cannot be promoted to a locked evaluation",
        )
        manifest = get("manifest.json")
        pre = get("reports/preflight.json")
        require(
            pre.get("adapter_loaded")
            and pre.get("success")
            and pre["precision"] == precision
            and pre["model_revision"] == REV
            and pre["run_id"] == cfg.experiment_fingerprint
            and pre["runtime"] == manifest["runtime"] == cfg.runtime
            and manifest["protocol"] == cfg.protocol
            and manifest["decoding_mode"] == c["decoding_mode"] == cfg.decoding_mode
            and pre["device"].startswith("cuda")
            and pre["cuda_sum"] == 2
            and cfg.runtime["packages"] == get("dependency_versions.json")
            and all(
                cfg.runtime["packages"][k] == v for k, v in pre["packages"].items()
            ),
            "Missing valid device, runtime or model proof",
        )
        stages = {
            k: get("stage_status/" + k + ".json")
            for k in (
                "preflight",
                "prepare",
                "probe",
                "smoke",
                "develop",
                "calibrate",
                *([] if pilot else ["test"]),
                "report",
                "export",
            )
        }
        ids = set()
        for stage, d in stages.items():
            require(
                d["stage"] == stage
                and d["status"]
                == (
                    "partial"
                    if pilot and stage in {"report", "export"}
                    else "completed"
                )
                and d["experiment_fingerprint"] == cfg.experiment_fingerprint
                and re.fullmatch("[a-zA-Z0-9_-]{1,80}", d["invocation_id"])
                and d["invocation_id"] not in ids,
                "Missing completed stage or stale invocation",
            )
            ids.add(d["invocation_id"])
        require(
            pre["invocation_id"] == stages["preflight"]["invocation_id"],
            "Stale preflight",
        )
        plan = get("splits.json")
        rows = [json.loads(line) for line in z.read("predictions.jsonl").splitlines()]
        require(
            all(
                manifest.get(k) == v
                for k, v in {
                    "schema_version": 2,
                    "experiment_fingerprint": cfg.experiment_fingerprint,
                    "repo_ref": ref,
                    "precision": precision,
                    "model": MODEL,
                    "revision": REV,
                    "dataset": CORD,
                    "dataset_revision": CORD_REV,
                    "plan_hash": stable(plan),
                    "predictions_hash": stable(rows),
                }.items()
            ),
            "Manifest mismatch",
        )
        expected = load(ROOT / "configs/expected_splits.json")
        require(len(plan) == len(expected) == 420, "Wrong split count")
        cohort = [c for c in plan if not pilot or c["split"] != "test"]
        require(
            len(cohort) == (260 if pilot else 420)
            and {r["id"] for r in rows} == {c["id"] for c in cohort},
            "Wrong cohort",
        )
        require(
            len(rows) == len(cohort) * len(ARMS) and not manifest["interrupted"],
            "Only complete paired evaluations can be published",
        )
        require(
            get("split_lock.json")
            == {"hash": stable(plan), "run": cfg.experiment_fingerprint},
            "Split lock mismatch",
        )
        linux = load(ROOT / "configs/kaggle_image_hashes.json")
        require(
            plan == expected
            or (
                stable(plan) == linux["plan_hash"]
                and all(case["images"] == linux["images"][case["id"]] for case in plan)
            ),
            "Unreviewed rendering set",
        )
        require(
            stages["prepare"]["counts"]["planned"] == 420
            and stages["export"]["counts"]["attempted"] == len(cohort),
            "Missing stage counts",
        )
        for stage, split in [
            ("develop", "development"),
            ("calibrate", "calibration"),
            *([] if pilot else [("test", "test")]),
        ]:
            require(
                stages[stage]["counts"]["attempted"]
                == sum(c["split"] == split for c in plan),
                "Incomplete split",
            )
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
        if pilot:
            require(
                "stage_status/test.json" not in z.namelist()
                and manifest["test"] == "unrun"
                and get("policy/locked_policy.json")
                == manifest["policy"]
                == policy_lock(plan, rows, cfg),
                "Unverified pilot or policy lock",
            )
        else:
            lock = get("policy/locked_policy.json")
            require(
                manifest["test"] in ("initial", "retest")
                and get("test_lock.json")
                == {"label": manifest["test"], "lock": stable(lock)}
                and lock == manifest["policy"] == policy_lock(plan, rows, cfg),
                "Invalid test lock",
            )
        check_pairs(cohort, rows, cfg)
        require(
            physical(rows) == manifest["physical_cost"]
            and manifest["physical_calls"] == manifest["physical_cost"]["calls"],
            "Physical accounting mismatch",
        )
        stats = metrics(plan, rows)
        require(
            stats == get("reports/metrics.json"),
            "Metrics disagree with deterministic replay",
        )
        comparison = get("reports/probe.json")
        status = stages["probe"]
        require(
            comparison.get("success") is True
            and comparison["invocation_id"]
            == status["counts"].get("reused_invocation", status["invocation_id"])
            and probe.check(comparison, plan, cfg) is None,
            "Missing matching paired development comparison",
        )
        smoke = get("reports/smoke.json")
        status = stages["smoke"]
        require(
            smoke.get("success") is True
            and smoke == manifest["latency"]
            and smoke["invocation_id"]
            == status["counts"].get("reused_invocation", status["invocation_id"])
            and smoke_check(smoke, plan, cfg) is None,
            "Successful model smoke required",
        )
        require(stats["failures"] == get("reports/failures.json"), "Altered failures")
    return cfg, manifest, plan, rows, stats


def publish(path, ref, precision):
    require(
        subprocess.check_output(
            ["git", "rev-parse", ref + "^{commit}"], text=True
        ).strip()
        == ref,
        "Unknown Git commit",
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
                "scripts/kaggle_runner.py",
                "requirements/kaggle.txt",
            ],
            cwd=ROOT,
        ),
        "Evaluated implementation differs. Use its checkout for verification.",
    )
    cfg, m, plan, rows, stats = verify(path, ref, precision)
    require(rows, "No recorded evidence")
    write_site(cfg, m, plan, rows, stats, path)


def write_site(cfg, m, plan, rows, stats, path):
    if m["test"] == "unrun":
        require(
            sha256(path.read_bytes()).hexdigest() == PILOT_SHA256 and len(rows) == 1300,
            "Unexpected pilot",
        )
        require(
            not load(ROOT / "apps/web/app/generated/reports.json").get("manifest", None)
            or load(ROOT / "apps/web/app/generated/reports.json")["manifest"]["test"]
            == "unrun",
            "Cannot replace a held-out run with a pilot",
        )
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
    by_id = {r["id"]: r for r in rows if r["arm"] == "B3"}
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
                    and digest == sha256(raw).hexdigest(),
                    "Synthetic image format differs",
                )
                im = decoded.copy()
                im.info.clear()
            # Retain the verified Kaggle pixels while stripping metadata.
            if m["test"] == "unrun":
                # Match the exact reviewed demo bytes. No receipt images are bundled.
                (target / name).write_bytes(raw)
            elif (
                not (target / name).exists()
                or sha256((target / name).read_bytes()).hexdigest() != digest
            ):
                im.save(target / name, "PNG")
            images.append("/evidence/" + name)
        recordings.append(
            {
                "id": case["id"],
                "title": "Invoice " + case["id"][:8],
                "subtitle": "Patram · Development B3 · " + case["stress"],
                "result": by_id[case["id"]]["result"],
                "images": images,
            }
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
            "physical_cost",
            "protocol",
            "decoding_mode",
            "interrupted",
        )
    }
    public["attempted_cases"] = len(rows) // len(ARMS)
    public["planned_cases"] = len(plan)
    public["fresh_ms"] = [x["fresh_ms"] for x in m["latency"]["examples"]]
    public["calibration"] = m["policy"]["calibration"]
    public["device"] = m["runtime"]["devices"]
    public["thresholds"] = m["policy"]["thresholds"] if m["policy"] else None
    if m["test"] != "unrun":
        with tempfile.TemporaryDirectory() as tmp:
            report(Path(tmp), plan, rows, cfg.model_dump())
            for p in (Path(tmp) / "reports").glob("*.png"):
                (target / p.name).write_bytes(p.read_bytes())
    save(target / "manifest.json", public)
    save(
        target / (cfg.experiment_fingerprint + ".json"), dict(manifest=public, **stats)
    )
    save(generated, dict(manifest=public, recordings=recordings, **site_rows(stats)))


def site_rows(stats):
    # Full evidence stays downloadable. Keep the initial client bundle small.
    samples = []
    for domain in ("invoice", "receipt"):
        for split in ("development", "calibration", "test"):
            samples.extend(
                [
                    r
                    for r in stats["failures"]
                    if r["domain"] == domain and r["split"] == split
                ][:4]
            )
    return {
        "slices": [
            r for r in stats["slices"] if r["slice"] == "all" or r["arm"] == "B4"
        ],
        "failures": samples,
        "curves": [],
    }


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
