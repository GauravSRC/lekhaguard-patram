"""Local failure details are kept separate from publishable stage summaries."""

import json
import os
import re
import traceback
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from pydantic import ValidationError

_session = ContextVar("diagnostic_session", default=None)
SENSITIVE = re.compile(
    r"(?i)https?://\S+|(?:\w*authorization|cookie|bearer|x-amz-\w+|x-goog-\w+|signature|api[_-]?key|[\w-]*token|credential|password|secret)\s*[:= ]+\s*[^\n]+|(?:hf_|gh[pousr]_|github_pat_|sk-)[\w.-]+|[A-Za-z0-9_-]{36,}\.[\w.-]{16,}"
)
HIDDEN = re.compile(
    r"(?i)<\s*/?(?:think|analysis|reasoning)|chain.of.thought|<\|(?:analysis|channel)|\breasoning\b"
)


def clean(value):
    text = str(value)
    for key in (
        "HF_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
        "SUPABASE_SERVICE_ROLE_KEY",
        "GITHUB_TOKEN",
    ):
        secret = os.environ.get(key)
        if secret:
            text = text.replace(secret, "[redacted]")
    if HIDDEN.search(text):
        return "[omitted]"
    return SENSITIVE.sub("[redacted]", text).splitlines()[0][:280] if text else ""


def start(out, c, stage, invocation):
    identity = {
        k: c.get(k)
        for k in ("repo_ref", "precision", "model_revision", "experiment_fingerprint")
    }
    return _session.set(
        dict(
            out=out / "diagnostics" / stage / invocation,
            meta=dict(**identity, stage=stage, invocation_id=invocation),
            count=0,
            last=None,
        )
    )


def stop(token):
    _session.reset(token)


def summary():
    s = _session.get()
    return s["last"] if s else None


def tensors(batch):
    return {
        k: dict(shape=list(t.shape), dtype=str(t.dtype), device=str(t.device))
        for k, t in batch.items()
        if all(hasattr(t, x) for x in ("shape", "dtype", "device"))
    }


def record(phase, exc, *, batch=None, excerpt=None):
    if getattr(exc, "_lg_phase", None):
        return exc._lg_phase
    try:
        exc._lg_phase = phase
    except (TypeError, AttributeError):
        pass
    s = _session.get()
    if not s:
        return phase
    s["count"] += 1
    code = type(exc).__name__
    s["last"] = {"phase": phase, "exception": code, "event": s["count"]}
    detail = {
        **s["meta"],
        **s["last"],
        "message": clean(exc),
        "frames": [
            dict(file=Path(f.filename).name, line=f.lineno, function=f.name)
            for f in traceback.extract_tb(exc.__traceback__)[-8:]
        ],
    }
    if isinstance(exc, ValidationError):
        detail["message"] = "validation failed"
        detail["errors"] = [
            {"type": x["type"], "path": clean(str(x["loc"]))}
            for x in exc.errors(include_input=False, include_url=False)[:6]
        ]
    if batch is not None:
        detail["tensors"] = tensors(batch)
    # Only failed smoke JSON can include a short, screened prefix of the final answer.
    if (
        s["meta"]["stage"] == "smoke"
        and isinstance(excerpt, str)
        and excerpt.lstrip().startswith("{")
        and not HIDDEN.search(excerpt)
        and not SENSITIVE.search(excerpt)
        and clean(excerpt) != "[omitted]"
    ):
        detail["answer_prefix"] = clean(excerpt)[:200]
    folder = s["out"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{s['count']:04d}.json").write_text(
        json.dumps(detail, indent=2), encoding="utf8"
    )
    return phase


@contextmanager
def phase(name, **details):
    try:
        yield
    except Exception as exc:
        record(name, exc, **details)
        raise
