"""Publish or replay the one reviewed, failed development smoke. Never import predictions."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json

from PIL import Image

from import_kaggle_results import inspect_zip, receipt, require
from lekhaguard.contracts import Provenance, Read
from lekhaguard.data import load, save, stable
from lekhaguard.experiment import ROOT, fingerprint
from lekhaguard.policy import decide, trim_margins

ARCHIVE = "3fd8f94ef57196454be4c5f802d0551a5088c6fc7afd2bafb3ee2b37ed72916b"
PUBLIC = "3b1cf4cfe095ee6dbcc6d5cb1150af10f7a64f155541353898387fd7e82c6304"
RUNTIME = "9234cf9f58fe8abef6c674016e9fdd2c1cd15cfbab39b32861e78a02cc1593c7"
WEB = ROOT / "apps/web"
DATA = WEB / "app/generated"
ASSETS = WEB / "public/evidence"
REPORT = ASSETS / "development-smoke.json"


def prepare(path):
    require(
        sha256(path.read_bytes()).hexdigest() == ARCHIVE,
        "Expected the reviewed partial evidence ZIP",
    )
    with ZipFile(path) as z:
        inspect_zip(z)
        receipt(z)

        def get(name):
            return json.loads(z.read(name))

        exp = get("experiment.json")
        report = get("reports/smoke.json")
        report.pop("diagnostic")
        manifest = get("manifest.json")
        plan = get("splits.json")
        require(
            stable(report) == PUBLIC
            and stable(exp["runtime"]) == RUNTIME
            and fingerprint(exp)
            == report["run_id"]
            == manifest["experiment_fingerprint"]
            and get("stage_status/smoke.json")["invocation_id"]
            == report["invocation_id"]
            and stable(plan)
            == manifest["plan_hash"]
            == load(ROOT / "configs/kaggle_image_hashes.json")["plan_hash"]
            and len(plan) == 420
            and sum(len(c["images"]) for c in plan) == 432
            and not z.read("predictions.jsonl")
            and not manifest["policy"]
            and not manifest["physical_calls"],
            "Unexpected evidence",
        )
        image = next(c for c in plan if c["id"] == report["examples"][0]["id"])[
            "images"
        ][0]
        raw = z.read("demo/" + image + ".png")
        require(sha256(raw).hexdigest() == image, "Wrong page")
        save(REPORT, report)
        (ASSETS / (image + ".png")).write_bytes(raw)


def replay(write=False):
    report = load(REPORT)
    require(stable(report) == PUBLIC, "Development report changed")
    plan = load(ROOT / "configs/expected_splits.json")
    images = load(ROOT / "configs/kaggle_image_hashes.json")["images"]
    reads = []
    for example in report["examples"]:
        case = next(c for c in plan if c["id"] == example["id"])
        require(
            case["split"] == "development"
            and example["input_sha256"] == stable(images[case["id"]]),
            "Mismatched source",
        )
        reads.extend(Read.model_validate(r) for r in example["reads"])
    observations = [o for r in reads for o in r.answer.fields.values()]
    require(
        len(reads) == 3
        and all(not r.error for r in reads)
        and len(observations) == 11
        and all(
            o.ambiguous and o.value is None and not o.label and not o.context
            for o in observations
        ),
        "Expected three parsed, all-unclear calls",
    )
    invoice = report["examples"][0]
    digest = images[invoice["id"]][0]
    page = ASSETS / (digest + ".png")
    require(sha256(page.read_bytes()).hexdigest() == digest, "Source bytes changed")
    with Image.open(page) as im:
        require(
            trim_margins(im) == reads[1].crop and list(im.size) == reads[0].page_size,
            "Wrong reread area",
        )
    p = Provenance(
        origin="recorded",
        arm="B3",
        prompt_version="pairs-2",
        policy_version="margin-recovery-2",
        precision=report["precision"],
        code_revision=report["code"],
        threshold=99,
        run_id=report["run_id"],
        runtime_signature=RUNTIME,
        max_new_tokens=1024,
        per_page_additional_reads=1,
    )
    # The archive stores the document decision and reads. Replay field explanations for the UI.
    result = decide(invoice["input_sha256"], "invoice", reads[:2], p)
    require(
        result.status == invoice["decision"] == "abstain"
        and all(f.raw is None for f in result.fields),
        "Changed decision",
    )
    demo = dict(
        id="smoke-" + invoice["id"],
        title="Kaggle · " + invoice["id"][:8],
        subtitle="Development smoke · abstained",
        result=result.model_dump(
            exclude={
                "provenance": {"decoding_mode"},
                "fields": {"__all__": {"provenance": {"decoding_mode"}}},
            }
        ),
        images=["/evidence/" + page.name],
    )
    summary = dict(
        run=report["run_id"],
        invocation=report["invocation_id"],
        source_sha=report["code"],
        archive_sha256=ARCHIVE,
        precision=report["precision"],
        device="Tesla T4",
        planned=len(plan),
        pages=sum(len(images[c["id"]]) for c in plan),
        benchmark_attempts=0,
        smoke_calls=len(reads),
        parsed=3,
        ambiguous=len(observations),
        usable=0,
        reason=report["reason"],
        output_tokens=[r.output_tokens for r in reads],
        input_tokens=[r.input_tokens for r in reads],
        generation_ms=[r.generation_ms for r in reads],
        load_ms=report["load_ms"],
        peak_bytes=report["peak_bytes"],
    )
    for name, data in [("preflight", summary), ("development", demo)]:
        file = DATA / (name + ".json")
        if write:
            save(file, data)
        require(load(file) == data, "Published replay differs")
    print(
        "Verified page, crop and abstention. 3 parsed calls, 11 unclear observations, 0/420 benchmark cases."
    )


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--prepare", type=Path)
    args = parser.parse_args()
    if args.prepare:
        prepare(args.prepare)
    replay(bool(args.prepare))
