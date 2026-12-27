"""Scoring sees gold. Runtime decisions do not."""

import csv
import math
from collections import Counter, defaultdict

import numpy as np

from .contracts import CORD, CORD_REV, MODEL, REQUIRED, REV
from .data import SPLITS, load, save, stable

ARMS = ["B0", "B1", "B2", "B3", "B4"]
GRID = [5, 15, 20, 30]
MINIMUM = {"answers": 10, "sources": 5, "recovered_answers": 5, "recovered_sources": 3}


def ratio(a, b):
    return a / b if b else None


def summary(planned, records, field=None, cut=None, intervals=True):
    n = Counter()
    recovered_sources = set()
    groups = defaultdict(lambda: [0, 0])
    for case in planned:
        keys = [k for k in case["gold"] if not field or k == field]
        n["planned_fields"] += len(keys)
        if case["id"] not in records:
            continue
        row = records[case["id"]]
        n["attempted"] += 1
        if not row.get("result"):
            n["failed"] += 1
            n["calls"] += row.get("calls", 0)
            continue
        res = row["result"]
        n["failed" if row["failed"] else "completed"] += 1
        n["calls"] += len(res["reads"])
        n["pixels"] += sum(x["pixels"] for x in res["reads"])
        n["tokens"] += sum(
            (x["input_tokens"] or 0) + (x["output_tokens"] or 0) for x in res["reads"]
        )
        n["model_ms"] += sum(x["elapsed_ms"] for x in res["reads"])
        n["crop_calls"] += sum(bool(x.get("crop")) for x in res["reads"])
        n["failed_calls"] += sum(bool(x.get("error")) for x in res["reads"])
        for name in ["preprocessing_ms", "generation_ms", "decode_ms"]:
            n[name] += sum(x.get(name, 0) for x in res["reads"])
        fields = {f["key"]: f for f in res["fields"]}
        correct = {}
        accepted = {}
        for k in keys:
            f = fields[k]
            v = case["gold"][k]
            ok = v is not None and f["normalized"] == v
            state = f["status"]
            if cut is not None and state != "abstain":
                eligible = f["risk"] <= cut
                # A threshold can only reject an ordinary B0 answer.
                if res["provenance"]["arm"] == "B0":
                    eligible = state == "accept" and cut >= 20
                state = "accept" if eligible else "review"
            n[state] += 1
            n["scored"] += 1
            n["supported"] += int(v is not None)
            n["extracted"] += int(ok)
            n["unsupported"] += int(v is None)
            correct[k] = ok
            accepted[k] = state == "accept"
            if accepted[k]:
                n["correct"] += int(ok)
                n["false_accept"] += int(v is None)
                if f.get("risk") == 30:
                    recovered_sources.add(case["source"])
                    n["recovered"] += 1
                    n["recovered_errors"] += int(not ok)
                pair = groups[case["source"]]
                pair[0] += int(ok)
                pair[1] += 1
        req = REQUIRED[case["domain"]]
        if cut is None and not field and set(req) <= set(keys):
            ok = all(correct[k] for k in req)
            n["critical_scored"] += 1
            n["critical_correct"] += int(ok)
            if all(accepted[k] for k in req) and res["status"] == "accept":
                n["auto_docs"] += 1
                n["auto_correct"] += int(ok)
            if case["stress"] == "clean":
                n["clean"] += 1
                n["false_reviews"] += int(res["status"] == "review")
        if case.get("business") and not field:
            n["business_cases"] += 1
            n["business_correct"] += int(
                case["business"] == res["business"][0]["status"]
            )
    n["planned"] = len(planned)
    n["unattempted"] = len(planned) - n["attempted"]
    n["attempted_fields"] = sum(
        sum(1 for k in c["gold"] if not field or k == field)
        for c in planned
        if c["id"] in records
    )
    n["unresolved"] = n["attempted_fields"] - n["scored"]
    acc = ratio(n["correct"], n["accept"])
    ci = None
    if len(groups) > 1 and intervals and acc not in (0, 1):
        v = np.array(list(groups.values()))
        rng = np.random.default_rng(20261226)
        sums = v[rng.integers(0, len(v), (1000, len(v)))].sum(axis=1)
        ci = np.quantile(sums[:, 0] / sums[:, 1], [0.025, 0.975]).tolist()
    return {
        **{
            k: n[k]
            for k in "planned attempted completed failed unattempted planned_fields attempted_fields scored unresolved accept correct review abstain supported extracted unsupported false_accept critical_scored critical_correct auto_docs auto_correct business_cases business_correct clean false_reviews calls tokens pixels model_ms recovered recovered_errors failed_calls crop_calls preprocessing_ms generation_ms decode_ms".split()
        },
        "recovered_sources": len(recovered_sources),
        "required_doc_errors": n["critical_scored"] - n["critical_correct"],
        "automatic_doc_errors": n["auto_docs"] - n["auto_correct"],
        "auto_doc_coverage": ratio(n["auto_docs"], n["critical_scored"]),
        "accuracy": acc,
        "risk": 1 - acc if acc is not None else None,
        "coverage": ratio(n["accept"], n["attempted_fields"]),
        "planned_coverage": ratio(n["accept"], n["planned_fields"]),
        "review_rate": ratio(n["review"], n["attempted_fields"]),
        "abstain_rate": ratio(n["abstain"], n["attempted_fields"]),
        "human_action": ratio(
            n["attempted_fields"] - n["accept"], n["attempted_fields"]
        ),
        "critical_accuracy": ratio(n["critical_correct"], n["critical_scored"]),
        "auto_doc_accuracy": ratio(n["auto_correct"], n["auto_docs"]),
        "business_accuracy": ratio(n["business_correct"], n["business_cases"]),
        "false_review_rate": ratio(n["false_reviews"], n["clean"]),
        "false_accept_rate": ratio(n["false_accept"], n["unsupported"]),
        "extraction_accuracy": ratio(n["extracted"], n["supported"]),
        "accepted_sources": len(groups),
        "ci95": ci,
        "upper_error95_by_source": 1 - math.pow(0.05, 1 / len(groups))
        if acc == 1
        else None,
    }


def calibration(plan, rows):
    thresholds = {}
    support = {}
    for domain in ("invoice", "receipt"):
        items = [
            c for c in plan if c["domain"] == domain and c["split"] == "calibration"
        ]
        thresholds[domain] = {"B0": 99, "B3": 99}
        support[domain] = {}
        for arm in ("B1", "B2", "B4"):
            records = {r["id"]: r for r in rows if r["arm"] == arm}
            grid = []
            for t in GRID:
                s = summary(items, records, cut=t, intervals=False)
                eligible = (
                    s["accept"] >= MINIMUM["answers"]
                    and s["accepted_sources"] >= MINIMUM["sources"]
                    and s["correct"] == s["accept"]
                    and (
                        t < 30
                        or (
                            s["recovered"] >= MINIMUM["recovered_answers"]
                            and s["recovered_sources"] >= MINIMUM["recovered_sources"]
                        )
                    )
                )
                grid.append(
                    dict(
                        threshold=t,
                        accepted=s["accept"],
                        errors=s["accept"] - s["correct"],
                        sources=s["accepted_sources"],
                        recovered=s["recovered"],
                        recovered_sources=s["recovered_sources"],
                        recovered_errors=s["recovered_errors"],
                        eligible=eligible,
                    )
                )
            selected = max(
                (p for p in grid if p["eligible"]),
                key=lambda p: (p["accepted"], -p["threshold"]),
                default=None,
            )
            threshold = selected["threshold"] if selected else -1
            thresholds[domain][arm] = threshold
            support[domain][arm] = dict(
                state="selected" if selected else "insufficient_calibration_evidence",
                threshold=threshold,
                selected=selected,
                points=grid,
            )
    return dict(
        thresholds=thresholds,
        calibration=support,
        minimum=MINIMUM,
        rule="Most accepted with zero observed errors and minimum support. Break ties toward lower rank. -1 disables acceptance.",
    )


def calibrate(plan, rows):
    return calibration(plan, rows)["thresholds"]


def metrics(plan, rows):
    slices = []
    failures = []
    curves = []
    for split in SPLITS:
        for domain in ("invoice", "receipt"):
            items = [c for c in plan if c["split"] == split and c["domain"] == domain]
            if not items:
                continue
            for arm in ARMS:
                records = {r["id"]: r for r in rows if r["arm"] == arm}
                tags = dict(split=split, domain=domain, arm=arm)
                base = summary(items, records)
                slices.append(dict(**tags, slice="all", **base))
                if not base["attempted"]:
                    continue
                for k in sorted({k for x in items for k in x["gold"]}):
                    slices.append(
                        dict(
                            **tags,
                            slice="field/" + k,
                            **summary([x for x in items if k in x["gold"]], records, k),
                        )
                    )
                for kind in sorted({x["stress"] for x in items}):
                    slices.append(
                        dict(
                            **tags,
                            slice="stress/" + kind,
                            **summary(
                                [x for x in items if x["stress"] == kind], records
                            ),
                        )
                    )
                for cut in GRID:
                    point = summary(items, records, cut=cut, intervals=False)
                    curves.append(
                        dict(
                            **tags,
                            cut=cut,
                            **{
                                k: point[k]
                                for k in (
                                    "coverage",
                                    "risk",
                                    "calls",
                                    "pixels",
                                    "model_ms",
                                    "accept",
                                    "correct",
                                    "attempted",
                                )
                            },
                        )
                    )
                for c in items:
                    row = records.get(c["id"])
                    if not row:
                        continue
                    result = row.get("result")
                    if row["failed"]:
                        failures.append(
                            dict(
                                **tags,
                                id=c["id"],
                                stress=c["stress"],
                                error="read_failed",
                            )
                        )
                    if not result:
                        continue
                    for f in result["fields"]:
                        key = f["key"]
                        if key not in c["gold"]:
                            continue
                        if (
                            f["status"] == "accept"
                            and (
                                f["normalized"] != c["gold"][key]
                                or c["gold"][key] is None
                            )
                        ) or (f["status"] != "accept" and c["gold"][key] is not None):
                            failures.append(
                                dict(
                                    **tags,
                                    id=c["id"],
                                    stress=c["stress"],
                                    field=key,
                                    error=f["status"],
                                    reasons=f["reasons"],
                                )
                            )
    return {
        "schema_version": 2,
        "slices": slices,
        "curves": curves,
        "failures": failures,
    }


def report(out, plan, rows, cfg):
    stats = metrics(plan, rows)
    root = out / "reports"
    save(root / "metrics.json", stats)
    save(root / "failures.json", stats["failures"])
    if stats["slices"]:
        with (root / "metrics.csv").open("w", newline="", encoding="utf8") as file:
            w = csv.DictWriter(file, fieldnames=stats["slices"][0].keys())
            w.writeheader()
            w.writerows(stats["slices"])
    manifest = {
        "schema_version": 2,
        "experiment_fingerprint": cfg["experiment_fingerprint"],
        "repo_ref": cfg["repo_ref"],
        "model": MODEL,
        "revision": REV,
        "precision": cfg["precision"],
        "dataset": CORD,
        "dataset_revision": CORD_REV,
        "plan_hash": stable(plan),
        "predictions_hash": stable(rows),
        "shared_first": True,
        "physical_calls": cfg.get("physical_calls"),
        "physical_cost": cfg.get("physical_cost"),
        "runtime": cfg.get("runtime"),
        "protocol": cfg.get("protocol"),
        "decoding_mode": cfg.get("decoding_mode"),
        "cost_scope": "Logical reads per arm. Physical calls use B0 plus B2 and B3 repeats. Probes, smoke and cold loads separate.",
        "interrupted": cfg.get("interrupted", {}),
        "processor_revision": REV,
        "settings": rows[0]["result"]["provenance"] if rows else None,
        "policy": load(out / "policy/locked_policy.json")
        if (out / "policy/locked_policy.json").exists()
        else None,
        "scope": "conditional on attempted cases",
        "test": cfg.get("test_label", "initial"),
        "latency": load(root / "smoke.json")
        if (root / "smoke.json").exists()
        else None,
    }
    save(out / "manifest.json", manifest)
    if stats["curves"]:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        for split in SPLITS:
            for domain in ("invoice", "receipt"):
                points = [
                    p
                    for p in stats["curves"]
                    if p["domain"] == domain and p["split"] == split
                ]
                if not points:
                    continue
                fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
                for arm in ARMS:
                    series = [p for p in points if p["arm"] == arm]
                    for ax, x, y in zip(
                        axes, ("coverage", "model_ms"), ("risk", "coverage")
                    ):
                        ax.plot(
                            [p[x] for p in series],
                            [p[y] for p in series],
                            "o-",
                            label=arm,
                        )
                        ax.set(xlabel=x, ylabel=y)
                axes[0].legend()
                fig.suptitle(f"{domain} / {split} • attempted only, shared first pass")
                fig.savefig(root / f"{domain}-{split}.png")
                plt.close(fig)
    print(
        "Paired cases",
        len(rows) // len(ARMS),
        "/",
        len(plan),
        "physical calls",
        cfg.get("physical_calls"),
        "test",
        manifest["test"],
    )
    for r in stats["slices"]:
        if r["attempted"] and r["slice"] == "all" and r["arm"] == "B4":
            print(
                r["domain"],
                r["split"],
                "correct / accepted",
                r["correct"],
                "/",
                r["accept"],
                "attempted fields",
                r["attempted_fields"],
            )
    return stats
