"""Package lekhaguard/ and approved locked_policy.json next to this file."""

import io
import json
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import gradio as gr
from lekhaguard.contracts import MODEL, REV, Provenance
from lekhaguard.ingest import render
from lekhaguard.patram import Unavailable, load_reader
from lekhaguard.policy import infer

import spaces
from supabase import create_client


@lru_cache(maxsize=1)
def engine():
    path = Path("locked_policy.json")
    if not path.exists():
        raise Unavailable("Missing validated policy")
    lock = json.loads(path.read_text())
    p = Provenance.model_validate(lock["policy"])
    if (
        p.model_id != MODEL
        or p.model_revision != REV
        or p.processor_revision != REV
        or p.run_id != lock["run"]
        or p.arm != "B4"
    ):
        raise Unavailable("Configuration mismatch")
    p.origin = "live"
    p.threshold = lock["thresholds"]["invoice"]["B4"]
    return load_reader(p.precision), p


@spaces.GPU(duration=120)
def run(doc):
    reader, policy = engine()
    result = infer(doc, reader, "invoice", policy)
    if result.input_sha256 != doc.digest or any(r.error for r in result.reads):
        raise ValueError("failed_read")
    return result.model_dump()


def process(ticket):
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
        return run(render(Path(path).read_bytes()))
    except Exception:
        raise gr.Error("Reading unavailable or unsupported document.") from None


with gr.Blocks(delete_cache=(3600, 3600), analytics_enabled=False) as demo:
    gr.Markdown(
        "# LekhaGuard\nPermitted public or fictional samples only. No real personal, banking or medical records. Files up to 10 MB and five pages."
    )
    file = gr.File(file_types=[".jpg", ".jpeg", ".png", ".pdf"])
    permitted = gr.Checkbox(label="I have permission to use this sample")
    gr.Button("Read with Patram").click(
        direct,
        [file, permitted],
        gr.JSON(),
        api_name="read",
        concurrency_id="worker",
        concurrency_limit=1,
    )
    gr.Button(visible=False).click(
        process,
        gr.Textbox(visible=False),
        gr.Textbox(visible=False),
        api_name="process",
        concurrency_id="worker",
        concurrency_limit=1,
    )
demo.queue(max_size=6).launch(max_file_size="10mb", show_error=False)
