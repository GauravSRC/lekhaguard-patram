"""Fixed development comparisons. Only summaries leave the private trace directory."""

from hashlib import sha256
import time

from PIL import Image

from .contracts import KEYS, REQUIRED
from .data import save
from .patram import Unavailable
from .policy import normalize, observation, read
from .wire import Request, FREE, GRAMMAR, PLAIN, COMPACT, compact, prompt as legacy

CAP_SECONDS = 720


def sources(plan):
    selected = {}
    for c in plan:
        if (
            c["split"] == "development"
            and c["domain"] == "invoice"
            and c["stress"] == "clean"
        ):
            selected.setdefault(c["layout"], c)
            if len(selected) == 3:
                return list(selected.values())
    raise Unavailable("Need three clean development layouts")


def matrix(mode):
    plain = Request(
        'What is the printed invoice number? Return only the number or "unclear" if missing.',
        [],
        PLAIN,
        FREE,
    )
    keys = KEYS["invoice"]
    short = Request(
        'Extract the invoice number as JSON. Return only {"kind":"invoice","invoice_id":"label: value"}. Use null if absent or "unclear" if unreadable.',
        ["invoice_id"],
        COMPACT,
        FREE,
    )
    old = legacy(keys, "invoice")
    new = compact(keys, "invoice", mode=mode)
    yield "plain", 0, plain
    for name, q in [("short", short), ("legacy", old), ("compact", new)]:
        for decode in (FREE, GRAMMAR):
            yield name, 0, q.with_mode(decode)
    yield "blank_plain", None, plain
    yield "different_plain", 1, plain
    yield "layout_2", 1, new
    yield "layout_3", 2, new
    yield "blank", None, new


def describe(plan, mode):
    cases = sources(plan)
    return [
        dict(
            task=name,
            source=cases[i]["id"] if i is not None else "blank",
            mode=q.mode,
            version=q.version,
            prompt_sha256=sha256(q.encode()).hexdigest(),
        )
        for name, i, q in matrix(mode)
    ]


def check(info, plan, cfg):
    if info.get("run_id") != cfg.experiment_fingerprint:
        return "probe_identity"
    mode = cfg.decoding_mode
    rows = info.get("rows", [])
    spec = describe(plan, mode)
    if len(rows) != len(spec) or any(
        any(row.get(k) != v for k, v in expected.items())
        for expected, row in zip(spec, rows)
    ):
        return "probe_plan"
    if rows[7]["error"] or rows[7]["echo"]:
        return "plain_blank_failed"
    if not rows[-1]["parsed"] or rows[-1]["nonempty"]:
        return "structured_blank_failed"
    candidates = [
        r
        for r in rows
        if r["task"] in {"compact", "layout_2", "layout_3"} and r["mode"] == mode
    ]
    if not all(r["parsed"] and r["correct"] >= 1 for r in candidates):
        return "insufficient_development_signal"
    return None


def execute(out, folder, plan, cfg, budget, load_reader, document, counts):
    start = time.monotonic()
    cases = sources(plan)
    images = [document(folder, c["images"]).pages[0] for c in cases]
    blank = Image.new("RGB", images[0].size, "white")
    reader = load_reader(cfg.precision)
    rows = describe(plan, cfg.decoding_mode)
    results = []
    counts["probe_calls"] = 0
    for row, (name, index, q) in zip(rows, matrix(cfg.decoding_mode)):
        budget.tick()
        if time.monotonic() - start >= CAP_SECONDS:
            raise Unavailable("Probe time limit")
        plain = []
        im = images[index] if index is not None else blank
        counts["probe_calls"] += 1
        r = read(
            reader,
            im,
            1,
            "invoice",
            q.targets,
            min(cfg.max_new_tokens, 96) if q.version == PLAIN else cfg.max_new_tokens,
            request=q,
            selection=name,
            plain_answers=plain,
        )
        results.append((r, index, plain))
        print(
            "probe",
            len(results),
            "/",
            len(rows),
            name,
            q.mode,
            r.error or "decoded",
            r.output_tokens,
            flush=True,
        )
    # All image choices, requests and model calls are finished before accessing labels.
    for row, (r, index, plain) in zip(rows, results):
        gold = cases[index]["gold"] if index is not None else {}
        usable = [
            k for k in r.targets if r.answer and observation(r, k, "invoice") == "valid"
        ]
        correct = sum(
            k in REQUIRED["invoice"]
            and normalize(k, r.answer.fields[k].value, "invoice") == gold.get(k)
            for k in usable
        )
        echo = False
        if plain:
            correct = int(plain[0].strip() == gold.get("invoice_id"))
            echo = index is None and any(
                c["gold"]["invoice_id"].casefold() in plain[0].casefold() for c in cases
            )
        row.update(
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            generation_ms=r.generation_ms,
            error=r.error,
            phase=r.failure_phase,
            parsed=r.answer is not None,
            usable=len(usable),
            nonempty=sum(bool(a.value) for a in r.answer.fields.values())
            if r.answer
            else None,
            correct=correct,
            echo=echo,
        )
    info = dict(
        run_id=cfg.experiment_fingerprint,
        invocation_id=cfg.execution.invocation_id,
        rows=rows,
        elapsed_ms=round(1000 * (time.monotonic() - start)),
    )
    reason = check(info, plan, cfg)
    info.update(success=reason is None, reason=reason)
    save(out / "reports/probe.json", info)
    if reason:
        raise Unavailable("Probe blocked - " + reason)
