import json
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

from .contracts import CORD_REV, Provenance, Strict, Decoding
from . import probe
from .runtime import signature
from . import diagnostics as diag
from .data import freeze, load, prepare, save, stable
from .ingest import Document
from .patram import Generation, Unavailable, load_reader, JournalMismatch
from .policy import decide, infer
from .smoke import execute as smoke, check as smoke_check
from .score import ARMS, GRID, calibration, report

ROOT = Path(__file__).resolve().parents[2]
STAGES = (
    "preflight",
    "prepare",
    "probe",
    "smoke",
    "develop",
    "calibrate",
    "test",
    "report",
    "export",
)
EXPENSIVE = STAGES[:7]
DEFAULT = load(ROOT / "configs/kaggle.json")


class Execution(Strict):
    run_locked_test: bool
    invocation_id: str = Field(pattern="^[a-zA-Z0-9_-]{1,80}$")
    stage: str
    test_label: Literal["initial", "retest"] = "initial"


class Config(Strict):
    schema_version: Literal[2]
    runtime: dict
    protocol: dict
    decoding_mode: Decoding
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
    max_gpu_minutes: int = Field(gt=0, le=480)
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
        "protocol",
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
    if not cfg.runtime or signature() != cfg.runtime:
        raise Unavailable(
            "Runtime identity missing or changed. Reinstall dependencies and select matching evidence."
        )
    if git_sha() != cfg.repo_ref or subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT
    ):
        raise Unavailable("Clean pinned checkout required")
    if not cfg.runtime["devices"]:
        raise Unavailable("CUDA device required")


def provenance(cfg, arm, threshold=99):
    return Provenance(
        decoding_mode=cfg.decoding_mode,
        precision=cfg.precision,
        code_revision=cfg.repo_ref,
        runtime_signature=stable(cfg.runtime),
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

    def __init__(self, reader, path, budget, invocation="offline"):
        self.invocation = invocation
        self.reader = reader
        self.path = path
        self.budget = budget
        self.i = 0

    def generate(self, image, prompt, max_tokens):
        self.budget.tick()
        self.i += 1
        p = self.path / f"{self.i}.json"
        key = stable(
            [
                sha256(image.tobytes()).hexdigest(),
                image.size,
                prompt,
                prompt.version,
                prompt.mode,
                max_tokens,
            ]
        )
        if p.exists():
            item = load(p)
            if item["key"] != key:
                raise JournalMismatch("Interrupted read identity mismatch")
            self.last_ms = item.get("ms", 0)
            if not item.get("out"):
                raise RuntimeError("prior_failure")
            return Generation(**item["out"])
        save(
            p,
            dict(
                key=key, invocation=self.invocation, pixels=image.width * image.height
            ),
        )
        start = time.monotonic()
        try:
            response = self.reader.generate(image, prompt, max_tokens)
            if diag.HIDDEN.search(response.text) or diag.SENSITIVE.search(
                response.text
            ):
                raise RuntimeError("unexpected_reasoning")
            self.last_ms = round(1000 * (time.monotonic() - start))
            save(
                p,
                dict(
                    key=key,
                    invocation=self.invocation,
                    out=vars(response),
                    ms=self.last_ms,
                ),
            )
            return response
        except Exception:
            self.last_ms = round(1000 * (time.monotonic() - start))
            save(p, dict(key=key, invocation=self.invocation, ms=self.last_ms))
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


def physical(rows):
    # The first pass is shared. Each B2/B3 repeat is an independent physical attempt.
    reads = [
        r
        for item in rows
        if item["arm"] in ("B0", "B2", "B3")
        for r in item["result"]["reads"]
        if item["arm"] == "B0" or r["region"] != "page"
    ]
    return dict(
        calls=len(reads),
        failed=sum(bool(r["error"]) for r in reads),
        crops=sum(bool(r["crop"]) for r in reads),
        missing_token_counts=sum(r["output_tokens"] is None for r in reads),
        **{
            key: sum(r[key] or 0 for r in reads)
            for key in (
                "input_tokens",
                "output_tokens",
                "pixels",
                "preprocessing_ms",
                "generation_ms",
                "decode_ms",
                "elapsed_ms",
            )
        },
    )


def preflight(out, cfg):
    import torch

    if not torch.cuda.is_available():
        raise Unavailable("CUDA unavailable")
    info = dict(
        invocation_id=cfg.execution.invocation_id,
        run_id=cfg.experiment_fingerprint,
        runtime=cfg.runtime,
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
        tensors=diag.tensors(batch),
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
        **calibration(plan, fitted),
        runtime=cfg.runtime,
        protocol=cfg.protocol,
        decoding_mode=cfg.decoding_mode,
        features=[
            "format",
            "role",
            "ambiguity",
            "disagreement",
            "model_label",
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
        "split_lock.json",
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
        "reports/probe.json",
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
        for stage in ("smoke", "preflight", "probe"):
            for p in sorted((out / "attempts" / stage).glob("*.json")):
                z.write(p, p.relative_to(out).as_posix())
    with zipfile.ZipFile(target.with_suffix(".tmp"), "a", zipfile.ZIP_DEFLATED) as z:
        hashes = {name: sha256(z.read(name)).hexdigest() for name in z.namelist()}
        z.writestr(
            "receipt.json",
            json.dumps(
                dict(
                    schema_version=2,
                    files=hashes,
                    export=load(out / "stage_status/export.json"),
                )
            ),
        )
    target.with_suffix(".tmp").replace(target)
    diagnostics = target.with_name("lekhaguard_diagnostics.zip")
    with zipfile.ZipFile(
        diagnostics.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED
    ) as z:
        for name in (
            "experiment.json",
            "runtime_before_install.json",
            "dependency_versions.json",
            "reports/preflight.json",
            "reports/smoke.json",
            "reports/probe.json",
        ):
            if (out / name).is_file():
                z.write(out / name, name)
        for folder_name in ("stage_status", "diagnostics", "attempts"):
            for p in (out / folder_name).rglob("*.json"):
                z.write(p, p.relative_to(out).as_posix())
        for png in (out / "diagnostics").glob("*/*/reads/*.png"):
            z.write(png, png.relative_to(out).as_posix())
    diagnostics.with_suffix(".tmp").replace(diagnostics)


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
    if stage in ("smoke", "probe", "preflight", "develop", "calibrate", "test"):
        gate(cfg)
    if stage == "preflight":
        preflight(out, cfg)
        return
    if stage == "prepare":
        if cfg.runtime and cfg.runtime != signature():
            raise Unavailable("Preparation runtime changed")
        if (
            sha256(
                (ROOT / "configs/expected_splits.json")
                .read_text(encoding="utf8")
                .encode()
            ).hexdigest()
            != cfg.protocol["split_sha256"]
        ):
            raise Unavailable("Frozen split definition changed")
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
                physical_cost=physical(rows),
                physical_calls=sum(1 for p in (out / "private").glob("*/*.json")),
                test_label=load(out / "test_lock.json")["label"]
                if (out / "test_lock.json").exists()
                else "unrun",
            ),
        )
        return "completed" if plan and len(rows) == len(plan) * len(ARMS) else "partial"
    if not plan:
        raise Unavailable("Run prepare first")
    probe_path = out / "reports/probe.json"
    comparison = load(probe_path) if probe_path.exists() else {}
    if stage == "probe":
        if comparison.get("success") and not probe.check(comparison, plan, cfg):
            counts["reused_invocation"] = comparison["invocation_id"]
            return
        if rows or (out / "test_lock.json").exists():
            raise Unavailable("Cannot change probe after benchmark exposure")
        probe.execute(out, folder, plan, cfg, budget, load_reader, document, counts)
        return
    if not comparison.get("success") or probe.check(comparison, plan, cfg):
        raise Unavailable("Complete paired development probe first")
    smoke_path = out / "reports/smoke.json"
    if stage == "smoke":
        if smoke_path.exists():
            previous = load(smoke_path)
            if previous.get("success") and not smoke_check(previous, plan, cfg):
                counts["reused_invocation"] = previous["invocation_id"]
                return
        smoke(out, folder, plan, cfg, budget, load_reader, document, provenance)
        return
    if (
        cfg.profile != "full"
        or not smoke_path.exists()
        or not load(smoke_path)["success"]
        or load(smoke_path)["run_id"] != cfg.experiment_fingerprint
        or smoke_check(load(smoke_path), plan, cfg)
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
            proxy = Journal(
                reader, out / "private" / c["id"], budget, cfg.execution.invocation_id
            )
            results = measure(doc, c["domain"], cfg, proxy, limits.get(c["domain"], {}))
            with diag.phase("serialization"):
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
        if counts["attempted"] % 10 == 0 or counts["attempted"] == len(subset):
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
    token = diag.start(out, c, stage, invocation)
    try:
        cfg = validate(c, stage)
        budget = Budget(out, cfg.max_gpu_minutes)
        if stage in EXPENSIVE:
            signal.signal(signal.SIGTERM, budget.stop)
        status = run(cfg, out, budget, counts) or "completed"
        if status == "partial":
            reason = "Incomplete plan; see attempted counts"
    except Exception as e:
        phase = diag.record(stage, e)
        if isinstance(e, TimeoutError):
            status, reason = "partial", "Cumulative budget exhausted or cancelled"
        elif isinstance(e, Unavailable):
            status, reason = "blocked", diag.clean(e)
        else:
            reason = f"{phase} failed ({type(e).__name__})"
    finally:
        diagnostic = diag.summary()
        diag.stop(token)
        if budget and stage in EXPENSIVE:
            budget.tick(False)
        if (
            stage in ("smoke", "preflight", "probe")
            and "reused_invocation" not in counts
        ):
            latest = out / "reports" / (stage + ".json")
            current = load(latest) if latest.exists() else {}
            if current.get("invocation_id") != invocation:
                current = {}
            current.update(
                invocation_id=invocation,
                run_id=c.get("experiment_fingerprint"),
                success=status == "completed",
                reason=reason,
                diagnostic=diagnostic,
            )
            save(latest, current)
            save(out / "attempts" / stage / (invocation + ".json"), current)
        message = dict(
            stage=stage,
            status=status,
            reason=reason,
            diagnostic=diagnostic,
            counts=counts,
            experiment_fingerprint=c.get("experiment_fingerprint", ""),
            invocation_id=invocation,
        )
        save(path, message)
        if stage == "export" and status in ("completed", "partial"):
            try:
                bundle(out, Path(cfg.cache_dir) / "images")
            except Exception as exc:
                status = "failed"
                message.update(
                    status=status, reason="Export failed (" + type(exc).__name__ + ")"
                )
                save(path, message)
        save(history, message)
        print(message)
    return status
