"""Package lekhaguard/ and approved locked_policy.json next to this file."""

import io
import json
import os
import uuid
from datetime import datetime, timezone
from hashlib import sha256
import tempfile
from threading import Timer
from pathlib import Path

import spaces
import gradio as gr
from lekhaguard.contracts import MODEL, REV, Provenance, PROMPT_VERSION, POLICY_VERSION
from lekhaguard.ingest import render
from lekhaguard.patram import Unavailable, load_reader
from lekhaguard.policy import infer

from lekhaguard.runtime import signature


def engine():
    path = Path("locked_policy.json")
    if not path.exists():
        raise Unavailable("Missing validated policy")
    lock = json.loads(path.read_text())
    descriptor = json.loads(Path("deployment.json").read_text())

    def digest(obj):
        return sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()

    if digest(lock) != descriptor["lock_hash"] or any(
        sha256((Path("lekhaguard") / name).read_bytes()).hexdigest() != expected
        for name, expected in descriptor["runtime_files"].items()
    ):
        raise Unavailable("Packaged policy or reader changed")
    p = Provenance.model_validate(lock["policy"])
    if (
        p.model_id != MODEL
        or p.model_revision != REV
        or p.processor_revision != REV
        or p.run_id != lock["run"]
        or p.arm != "B4"
        or p.code_revision != descriptor["evaluated_ref"]
        or p.precision != "nf4_fp16"
        or p.prompt_version != PROMPT_VERSION
        or p.policy_version != POLICY_VERSION
        or lock["protocol"]["prompt"] != p.prompt_version
        or lock["protocol"]["policy"] != p.policy_version
        or p.decoding_mode != lock["decoding_mode"]
        or p.decoding_mode != descriptor["decoding_mode"]
        or p.runtime_signature != digest(lock["runtime"])
    ):
        raise Unavailable("Configuration mismatch")
    p.origin = "live"
    p.threshold = lock["thresholds"]["invoice"]["B4"]
    p.runtime_signature = digest(signature())
    return load_reader(p.precision), p, descriptor["release"], lock["run"]


# ZeroGPU emulates CUDA during startup. Inference remains inside the leased function.
READER, POLICY, RELEASE, EVALUATION = engine()


@spaces.GPU(duration=120)
def run(doc):
    if len(doc.pages) != 1:
        raise Unavailable("One page per request")
    policy = POLICY.model_copy(update={"run_id": RELEASE[:12] + "-" + uuid.uuid4().hex})
    result = infer(doc, READER, "invoice", policy)
    if result.input_sha256 != doc.digest or any(r.error for r in result.reads):
        raise ValueError("failed_read")
    return result.model_dump()


def process(ticket):
    from supabase import create_client

    target = str(uuid.UUID(ticket))
    client = create_client(
        os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    )

    def update(state, values):
        return (
            client.table("jobs")
            .update(values)
            .eq("id", target)
            .eq("state", state)
            .gt("expires_at", datetime.now(timezone.utc).isoformat())
            .execute()
            .data
        )

    rows = update("queued", {"state": "running"})
    if not rows:
        return "closed"
    job = rows[0]
    folder = job["owner_id"] + "/" + target + "/"
    bucket = client.storage.from_("bills")
    written = []
    try:
        doc = render(bucket.download(folder + "input"), job["mime"])
        if doc.digest != job["input_hash"]:
            raise ValueError("input_changed")
        result = run(doc)
        for i, im in enumerate(doc.pages, 1):
            buf = io.BytesIO()
            im.save(buf, "PNG")
            path = folder + str(i) + ".png"
            bucket.upload(path, buf.getvalue(), {"content-type": "image/png"})
            written.append(path)
        if update(
            "running", dict(result=result, pages=len(doc.pages), state="completed")
        ):
            return "closed"
    except Unavailable:
        update("running", dict(state="unavailable"))
    except Exception:
        update("running", dict(state="failed"))
    if written:
        bucket.remove(written)
    return "closed"


def direct(path, permission):
    if not permission or not path:
        raise gr.Error("Confirm permission and choose a sample.")
    try:
        source = Path(path)
        if source.stat().st_size > 10_000_000:
            raise ValueError("oversize")
        doc = render(source.read_bytes())
        if len(doc.pages) != 1:
            raise ValueError("page count")
        result = run(doc)
        table = [
            [
                f["key"].replace("_", " "),
                f["raw"] or "—",
                f["status"],
                str(f["page"]),
                ", ".join(f["reasons"]).replace("_", " "),
            ]
            for f in result["fields"]
        ]
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf8"
        ) as file:
            json.dump(
                dict(
                    result=result,
                    evaluation=EVALUATION,
                    deployment=RELEASE,
                    scope="Native GPU demonstration. Verify each value manually.",
                ),
                file,
                indent=2,
            )
        cleanup = Timer(600, Path(file.name).unlink, kwargs={"missing_ok": True})
        cleanup.daemon = True
        cleanup.start()
        return (
            "Page 1 · "
            + result["status"].upper()
            + " · Printed arithmetic "
            + result["business"][0]["status"],
            doc.pages[0],
            table,
            file.name,
        )
    except Exception:
        raise gr.Error(
            "Reading unavailable. Check the file and GPU queue, then retry with one permitted page."
        ) from None


with gr.Blocks(delete_cache=(600, 600), analytics_enabled=False) as demo:
    gr.Markdown("# LekhaGuard · Read one invoice")
    gr.Markdown(
        "Use a fictional or permitted public sample. JPG, PNG or single-page PDF up to 10 MB. "
        "Never upload real personal, medical or bank details. This is a live ZeroGPU demonstration. "
        "Verify every value manually. Kaggle accuracy does not transfer to this hardware."
    )
    permitted = gr.Checkbox(label="I have permission to process this sample")
    file = gr.File(file_types=[".jpg", ".jpeg", ".png", ".pdf"])
    submit = gr.Button("Read with Patram", variant="primary")
    status = gr.Textbox(label="Review status", interactive=False)
    with gr.Row():
        image = gr.Image(label="Source page", interactive=False)
        table = gr.Dataframe(
            headers=["Field", "Printed value", "Decision", "Page", "Reason"],
            datatype=["str"] * 5,
            interactive=False,
        )
    download = gr.File(label="Download JSON", interactive=False)
    event = submit.click(
        direct,
        [file, permitted],
        [status, image, table, download],
        api_name="read",
        concurrency_id="worker",
        concurrency_limit=1,
    )
    gr.Button("Cancel queued request").click(fn=None, cancels=[event], queue=False)
    if all(os.environ.get(k) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")):
        gr.Button(visible=False).click(
            process,
            gr.Textbox(visible=False),
            gr.Textbox(visible=False),
            api_name="process",
            concurrency_id="worker",
            concurrency_limit=1,
        )
demo.queue(max_size=6).launch(max_file_size="10mb", show_error=False)
