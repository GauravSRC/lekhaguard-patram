import json
import os
import re
import signal
import subprocess
import time
import zipfile
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from PIL import Image
from pydantic import Field

from .contracts import CORD_REV, Provenance, Strict
from .data import freeze, load, prepare, save, stable
from .ingest import Document
from .patram import Generation, Unavailable, load_reader
from .policy import decide, infer, read
from .score import ARMS, GRID, calibrate, report

ROOT = Path(__file__).resolve().parents[2]
STAGES = (
    "preflight",
    "prepare",
    "smoke",
    "develop",
    "calibrate",
    "test",
    "report",
    "export",
)
EXPENSIVE = STAGES[:6]
DEFAULT = load(ROOT / "configs/kaggle.json")


class Execution(Strict):
    run_locked_test: bool
    invocation_id: str = Field(pattern="^[a-zA-Z0-9_-]{1,80}$")
    stage: str
    test_label: Literal["initial", "retest"] = "initial"


class Config(Strict):
    schema_version: Literal[1]
    repo_url: str
    repo_ref: str = Field(pattern="^[a-f0-9]{40}$")
    model_id: str
    model_revision: str
    precision: Literal["nf4_fp16", "bf16", "fp16"]
    max_new_tokens: int = Field(ge=64, le=4096)
    per_page_additional_reads: int = Field(ge=0, le=2)
    seed: int = Field(ge=0)
    profile: Literal["smoke", "full"]
    resume: Literal[True]
    output_dir: str = Field(min_length=1)
    cache_dir: str = Field(min_length=1)
    max_gpu_minutes: int = Field(gt=0)
    public_dataset: str
    public_dataset_plan: dict
    synthetic_plan: dict
    extra_datasets: list[dict]
    safety: dict
    reference_versions: dict
    execution: Execution
    experiment_fingerprint: str


MUTABLE = {
    "profile",
    "resume",
    "output_dir",
    "cache_dir",
    "max_gpu_minutes",
    "execution",
    "experiment_fingerprint",
}


def fingerprint(c):
    return stable({k: v for k, v in c.items() if k not in MUTABLE})


def validate(c, stage):
    cfg = Config.model_validate(c)
    for k in (
        "schema_version",
        "repo_url",
        "model_id",
        "model_revision",
        "public_dataset",
        "public_dataset_plan",
        "synthetic_plan",
        "safety",
        "reference_versions",
    ):
        if stable(DEFAULT[k]) != stable(c[k]):
            raise ValueError("plan_mismatch")
    if cfg.extra_datasets:
        raise Unavailable(
            "Supplementary inputs require a reviewed licence and dedicated adapter"
        )
    if cfg.seed != DEFAULT["seed"]:
        raise ValueError("Frozen seed changed")
    if (
        cfg.execution.stage != stage
        or stage not in STAGES
        or fingerprint(c) != cfg.experiment_fingerprint
    ):
        raise ValueError("stage_or_identity_mismatch")
    return cfg


def git_sha():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()


def gate(cfg):
    if (
        not Path("/kaggle/working").is_dir()
        or not os.getenv("KAGGLE_KERNEL_RUN_TYPE")
        and not Path("/kaggle/input").is_dir()
    ):
        raise Unavailable("GPU stages require Kaggle")
    if git_sha() != cfg.repo_ref or subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=ROOT
    ):
        raise Unavailable("Clean pinned checkout required")


def provenance(cfg, arm, threshold=99):
    return Provenance(
        precision=cfg.precision,
        run_id=cfg.experiment_fingerprint,
        origin="recorded",
        arm=arm,
        threshold=threshold,
        max_new_tokens=cfg.max_new_tokens,
        per_page_additional_reads=cfg.per_page_additional_reads,
    )


class Budget:
    def __init__(self, out, minutes):
        self.path = out / "elapsed.json"
        self.base = max(
            load(self.path)["seconds"] if self.path.exists() else 0,
            load(out / "notebook_budget.json")["used_stage_seconds"]
            if (out / "notebook_budget.json").exists()
            else 0,
        )
        self.start = time.monotonic()
        self.cap = minutes * 60
        self.cancel = False

    def tick(self, check=True):
        elapsed = self.base + time.monotonic() - self.start
        save(self.path, dict(seconds=elapsed))
        if check and (self.cancel or elapsed >= self.cap):
            raise TimeoutError("budget")

    def stop(self, *args):
        self.cancel = True


def document(folder, images):
    pages = []
    for digest in images:
        path = folder / (digest + ".png")
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("mutated_image")
        with Image.open(path) as im:
            pages.append(im.convert("RGB"))
    return Document(stable(images), pages, [])


class Journal:
    """One immutable record per attempted call. Interrupted calls become failures on resume."""

    def __init__(self, reader, path, budget):
        self.reader = reader
        self.path = path
        self.budget = budget
        self.i = 0

    def generate(self, image, prompt, max_tokens):
        self.budget.tick()
        self.i += 1
        p = self.path / f"{self.i}.json"
        key = stable(
            [sha256(image.tobytes()).hexdigest(), image.size, prompt, max_tokens]
        )
        if p.exists():
            item = load(p)
            if item["key"] != key:
                raise Unavailable("Interrupted read identity mismatch")
            self.last_ms = item.get("ms", 0)
            if not item.get("out"):
                raise RuntimeError("prior_failure")
            return Generation(**item["out"])
        save(p, dict(key=key))
        start = time.monotonic()
        try:
            response = self.reader.generate(image, prompt, max_tokens)
            if re.search(r"<think|chain.of.thought|reasoning", response.text, re.I):
                raise RuntimeError("unexpected_reasoning")
            self.last_ms = round(1000 * (time.monotonic() - start))
            save(p, dict(key=key, out=vars(response), ms=self.last_ms))
            return response
        except Exception:
            self.last_ms = round(1000 * (time.monotonic() - start))
            save(p, dict(key=key, ms=self.last_ms))
            raise


def measure(doc, domain, cfg, reader, limits):
    def prov(a):
        return provenance(cfg, a, limits.get(a, 99))

    base = infer(doc, reader, domain, prov("B0"))
    checked = decide(doc.digest, domain, base.reads, prov("B1"))
    uniform = infer(doc, reader, domain, prov("B2"), base.reads)
    adaptive = infer(doc, reader, domain, prov("B3"), base.reads)
    locked = decide(doc.digest, domain, adaptive.reads, prov("B4"))
    return [base, checked, uniform, adaptive, locked]


def smoke(out, folder, plan, cfg, budget):
    import torch

    start = time.monotonic()
    reader = load_reader(cfg.precision)
    load_ms = round((time.monotonic() - start) * 1000)
    sample = [
        c for c in plan if c["split"] == "development" and c["stress"] == "clean"
    ][:2]
    runs = []
    for i, c in enumerate(sample):
        doc = document(folder, c["images"])
        budget.tick()
        start = time.monotonic()
        result = infer(doc, reader, "invoice", provenance(cfg, "B3"))
        elapsed = round((time.monotonic() - start) * 1000)
        if i == 0 and not any(r.crop for r in result.reads):
            im = doc.pages[0]
            result.reads.append(
                read(
                    reader,
                    im,
                    1,
                    "invoice",
                    ["total"],
                    cfg.max_new_tokens,
                    [0, im.height // 3, im.width, im.height],
                )
            )
        runs.append(
            dict(
                id=c["id"],
                fresh_ms=elapsed,
                reads=[r.model_dump() for r in result.reads],
            )
        )
    calls = [r for x in runs for r in x["reads"]]
    ok = (
        len(runs) == 2
        and any(r["crop"] for r in calls)
        and all(r["answer"] for r in calls)
    )
    pages = sum(len(c["images"]) for c in plan)
    estimate = (
        pages
        * (1 + 2 * cfg.per_page_additional_reads)
        * sum(r["elapsed_ms"] for r in calls)
        / max(1, len(calls))
        / 60000
    )
    save(
        out / "reports/smoke.json",
        dict(
            success=ok,
            run_id=cfg.experiment_fingerprint,
            load_ms=load_ms,
            examples=runs,
            estimate_minutes=estimate,
            peak_bytes=torch.cuda.max_memory_allocated(),
        ),
    )
    if not ok:
        raise Unavailable("Smoke failed; inspect reports/smoke.json")


def preflight(out, cfg):
    import torch

    if not torch.cuda.is_available():
        raise Unavailable("CUDA unavailable")
    info = dict(
        devices=[
            dict(
                name=torch.cuda.get_device_name(i),
                bytes=torch.cuda.get_device_properties(i).total_memory,
            )
            for i in range(torch.cuda.device_count())
        ],
        cuda=torch.version.cuda,
        packages={
            k: version(k)
            for k in [
                "torch",
                "torchvision",
                "transformers",
                "accelerate",
                "bitsandbytes",
            ]
        },
        cuda_sum=torch.ones(2, device="cuda").sum().item(),
    )
    save(out / "reports/preflight.json", info)
    if info["packages"]["transformers"] != "4.57.6":
        raise Unavailable("Transformers version mismatch")
    if cfg.precision == "bf16" and not torch.cuda.is_bf16_supported():
        raise Unavailable("BF16 unavailable")
    reader = load_reader(cfg.precision)
    batch = reader.inputs(
        Image.new("RGB", (160, 192), "white"), "Read the invoice number."
    )
    if not {
        "input_ids",
        "pixel_values",
        "image_token_pooling",
        "image_grids",
        "image_num_crops",
    } <= set(batch):
        raise Unavailable("Patram processor did not emit image tensors")
    info.update(
        model_revision=reader.model.config._commit_hash,
        device=str(reader.model.device),
        precision=cfg.precision,
        adapter_loaded=True,
        processor_input_tokens=int(batch["input_ids"].shape[1]),
        peak_bytes=torch.cuda.max_memory_allocated(0),
        inference="pending smoke",
    )
    save(out / "reports/preflight.json", info)


def policy_lock(plan, rows, cfg):
    ids = {x["id"] for x in plan if x["split"] != "test"}
    fitted = [r for r in rows if r["id"] in ids]
    if len(fitted) != len(ids) * len(ARMS):
        raise Unavailable("Complete development and calibration first")
    return dict(
        run=cfg.experiment_fingerprint,
        manifest=stable(plan),
        evidence=stable(fitted),
        thresholds=calibrate(plan, fitted),
        features=[
            "format",
            "role",
            "ambiguity",
            "disagreement",
            "context",
            "required",
            "missing",
            "provider_error",
        ],
        policy=provenance(cfg, "B4").model_dump(),
        grid=GRID,
        cord_revision=CORD_REV,
    )


def guard_test(out, plan, rows, cfg):
    if not cfg.execution.run_locked_test:
        raise Unavailable("Locked test needs explicit authorization")
    path = out / "policy/locked_policy.json"
    if not path.exists() or load(path) != policy_lock(plan, rows, cfg):
        raise Unavailable("Missing or modified frozen policy")
    freeze(
        out / "test_lock.json",
        dict(label=cfg.execution.test_label, lock=stable(load(path))),
    )
    return load(path)["thresholds"]


def collect(out, plan):
    return [
        r
        for c in plan
        if (path := out / "records" / (c["id"] + ".json")).exists()
        for r in load(path)
    ]


def prediction_file(out, rows):
    target = out / "predictions.jsonl"
    tmp = target.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf8")
    tmp.replace(target)


def bundle(out, folder=None):
    names = [
        "experiment.json",
        "splits.json",
        "policy/locked_policy.json",
        "predictions.jsonl",
        "manifest.json",
        "test_lock.json",
        "runtime_before_install.json",
        "dependency_versions.json",
        "elapsed.json",
        "reports/metrics.csv",
        "reports/metrics.json",
        "reports/smoke.json",
        "reports/preflight.json",
        "reports/failures.json",
    ]
    target = out / "exports/lekhaguard_evidence.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            if (out / name).is_file():
                z.write(out / name, name)
        for path in (out / "reports").glob("*.png"):
            z.write(path, path.relative_to(out).as_posix())
        for path in (out / "stage_status").glob("*.json"):
            z.write(path, path.relative_to(out).as_posix())
        z.write(ROOT / "docs/data_card.md", "data_card.md")
        if folder and (out / "splits.json").exists():
            for c in [
                case
                for case in load(out / "splits.json")
                if case["split"] == "development" and case["domain"] == "invoice"
            ][:3]:
                for digest in c["images"]:
                    asset = folder / (digest + ".png")
                    if (
                        asset.exists()
                        and sha256(asset.read_bytes()).hexdigest() == digest
                        and "demo/" + asset.name not in z.namelist()
                    ):
                        z.write(asset, "demo/" + asset.name)
    target.with_suffix(".tmp").replace(target)


def run(cfg, out, budget, counts):
    stage = cfg.execution.stage
    cache = Path(cfg.cache_dir)
    folder = cache / "images"
    data = cfg.model_dump()
    identity = {k: v for k, v in data.items() if k not in MUTABLE}
    freeze(
        out / "experiment.json",
        dict(**identity, experiment_fingerprint=cfg.experiment_fingerprint),
    )
    if stage in EXPENSIVE:
        budget.tick()
    if stage in ("smoke", "preflight", "develop", "calibrate", "test"):
        gate(cfg)
    if stage == "preflight":
        preflight(out, cfg)
        return
    if stage == "prepare":
        plan = prepare(out, cache, cfg.seed)
        expected = load(ROOT / "configs/expected_splits.json")
        if [{k: v for k, v in x.items() if k != "images"} for x in plan] != [
            {k: v for k, v in x.items() if k != "images"} for x in expected
        ]:
            raise Unavailable("Plan differs from preregistration")
        freeze(
            out / "split_lock.json",
            dict(hash=stable(plan), run=cfg.experiment_fingerprint),
        )
        counts["planned"] = len(plan)
        return
    plan = load(out / "splits.json") if (out / "splits.json").exists() else []
    if plan and load(out / "split_lock.json") != dict(
        hash=stable(plan), run=cfg.experiment_fingerprint
    ):
        raise Unavailable("Split lock mismatch")
    rows = collect(out, plan)
    counts.update(planned=len(plan), attempted=len(rows) // len(ARMS))
    partial = [
        c["id"]
        for c in plan
        if not (out / "records" / (c["id"] + ".json")).exists()
        and (out / "private" / c["id"] / "1.json").exists()
    ]
    counts["in_progress"] = len(partial)
    if stage in ("report", "export"):
        prediction_file(out, rows)
        report(
            out,
            plan,
            rows,
            dict(
                **data,
                interrupted={
                    uid: len(list((out / "private" / uid).glob("*.json")))
                    for uid in partial
                },
                physical_calls=sum(1 for p in (out / "private").glob("*/*.json")),
                test_label=load(out / "test_lock.json")["label"]
                if (out / "test_lock.json").exists()
                else "unrun",
            ),
        )
        if stage == "export":
            bundle(out, folder)
        return "completed" if plan and len(rows) == len(plan) * len(ARMS) else "partial"
    if not plan:
        raise Unavailable("Run prepare first")
    smoke_path = out / "reports/smoke.json"
    if stage == "smoke":
        if not smoke_path.exists() or not load(smoke_path)["success"]:
            smoke(out, folder, plan, cfg, budget)
        return
    if (
        cfg.profile != "full"
        or not smoke_path.exists()
        or not load(smoke_path)["success"]
        or load(smoke_path)["run_id"] != cfg.experiment_fingerprint
    ):
        raise Unavailable("Matching smoke and full profile required")
    if stage == "calibrate" and any(
        not (out / "records" / (c["id"] + ".json")).exists()
        for c in plan
        if c["split"] == "development"
    ):
        raise Unavailable("Development must finish before calibration")
    limits = guard_test(out, plan, rows, cfg) if stage == "test" else {}
    split = {"develop": "development", "calibrate": "calibration", "test": "test"}[
        stage
    ]
    subset = [x for x in plan if x["split"] == split]
    counts.update(planned=len(subset), attempted=0, completed=0, failed=0)
    reader = None
    for c in sorted(subset, key=lambda x: x["id"]):
        path = out / "records" / (c["id"] + ".json")
        if not path.exists():
            budget.tick()
            reader = reader or load_reader(cfg.precision)
            doc = document(folder, c["images"])
            proxy = Journal(reader, out / "private" / c["id"], budget)
            results = measure(doc, c["domain"], cfg, proxy, limits.get(c["domain"], {}))
            freeze(
                path,
                [
                    dict(
                        id=c["id"],
                        arm=r.provenance.arm,
                        failed=any(bool(a.error) for a in r.reads),
                        result=r.model_dump(),
                    )
                    for r in results
                ],
            )
        counts["attempted"] += 1
        counts[
            "failed" if any(row["failed"] for row in load(path)) else "completed"
        ] += 1
        print(stage, counts, flush=True)
    if stage == "calibrate":
        freeze(
            out / "policy/locked_policy.json",
            policy_lock(plan, collect(out, plan), cfg),
        )


def dispatch(c, stage):
    out = Path(c["output_dir"])
    invocation = c.get("execution", {}).get("invocation_id", "")
    if stage not in STAGES or not re.fullmatch("[a-zA-Z0-9_-]{1,80}", invocation):
        raise ValueError("bad stage or invocation")
    path = out / "stage_status" / (stage + ".json")
    history = path.parent / "history" / stage / (invocation + ".json")
    if history.exists():
        raise ValueError("new invocation ID required")
    counts = {}
    status = "failed"
    reason = ""
    budget = None
    try:
        cfg = validate(c, stage)
        budget = Budget(out, cfg.max_gpu_minutes)
        if stage in EXPENSIVE:
            signal.signal(signal.SIGTERM, budget.stop)
        status = run(cfg, out, budget, counts) or "completed"
        if status == "partial":
            reason = "Incomplete plan; see attempted counts"
    except TimeoutError:
        status, reason = "partial", "Cumulative budget exhausted or cancelled"
    except Unavailable as e:
        status, reason = "blocked", str(e)
    except Exception as e:
        reason = type(e).__name__ + " at " + str(e.__traceback__.tb_lineno)
    finally:
        if budget and stage in EXPENSIVE:
            budget.tick(False)
        if stage == "smoke" and not (out / "reports/smoke.json").exists():
            save(out / "reports/smoke.json", dict(success=False, reason=reason))
        message = dict(
            stage=stage,
            status=status,
            reason=reason,
            counts=counts,
            experiment_fingerprint=c.get("experiment_fingerprint", ""),
            invocation_id=invocation,
        )
        save(history, message)
        save(path, message)
        print(message)
    return status
