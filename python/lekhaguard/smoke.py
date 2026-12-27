"""Shared smoke contract for the GPU producer and CPU verification."""

import time

from .contracts import KEYS, Read
from .data import save, stable
from .patram import Unavailable
from .policy import normalize, read, trim_margins


def samples(plan):
    return [
        next(c for c in plan if c["split"] == "development" and c["stress"] == stress)
        for stress in ("clean", "cord")
    ]


def check(report, plan, cfg):
    """Gold is consulted only here, after ALL calls and crop choices are complete."""
    if (
        report["run_id"] != cfg.experiment_fingerprint
        or report["code"] != cfg.repo_ref
        or report["model"] != cfg.model_revision
        or report["precision"] != cfg.precision
        or report.get("decoding_mode") != cfg.decoding_mode
        or report.get("protocol") != cfg.protocol
    ):
        return "identity_mismatch"
    cases = samples(plan)
    if len(report["examples"]) != 2:
        return "missing_examples"
    for i, (case, example) in enumerate(zip(cases, report["examples"])):
        domain = case["domain"]
        if example["id"] != case["id"] or example["input_sha256"] != stable(
            case["images"]
        ):
            return "wrong_smoke_source"
        calls = [Read.model_validate(r) for r in example["reads"]]
        if len(calls) != (1 if i else 2) or calls[0].crop is not None:
            return "unexpected_call_count"
        for j, r in enumerate(calls):
            if r.error:
                return f"{domain} read {j + 1} {r.error} ({r.failure_phase}, {r.exception})"
            if not r.answer or not r.output_tokens or not r.input_tokens:
                return "empty_generation"
            if r.targets != (["total"] if j else list(KEYS[domain])) or set(
                r.answer.fields
            ) != set(r.targets):
                return "wrong_field_set"
            if r.page != 1 or len(r.page_size) != 2:
                return "invalid_page"
            if j:
                if (
                    not r.crop
                    or r.region != "margin_trim"
                    or not (0 < r.pixels < calls[0].pixels)
                ):
                    return "crop_not_exercised"
                if not normalize("total", r.answer.fields["total"].value, domain):
                    return "crop_no_amount"
            elif r.answer.kind != domain:
                return "wrong_document_identity"
            elif i == 0:
                hits = [
                    k
                    for k in ("supplier", "invoice_id", "date", "total")
                    if normalize(k, r.answer.fields[k].value, domain) == case["gold"][k]
                ]
                if len(hits) < 2 or not any(k in hits for k in ("invoice_id", "total")):
                    return "insufficient_invoice_signal"
            elif not any(
                normalize(k, a.value, domain) for k, a in r.answer.fields.items()
            ):
                return "receipt_no_amount"
    return None


def execute(out, folder, plan, cfg, budget, load_reader, document, provenance):
    import torch

    if cfg.per_page_additional_reads < 1:
        raise Unavailable("Contextual smoke requires a one-read allowance")
    start = time.monotonic()
    reader = load_reader(cfg.precision)
    load_ms = round((time.monotonic() - start) * 1000)
    runs = []
    from .policy import decide

    for i, c in enumerate(samples(plan)):
        budget.tick()
        started = time.monotonic()
        doc = document(folder, c["images"])
        im = doc.pages[0]
        domain = c["domain"]
        calls = [
            read(
                reader,
                im,
                1,
                domain,
                KEYS[domain],
                cfg.max_new_tokens,
                mode=cfg.decoding_mode,
            )
        ]
        if i == 0:
            budget.tick()
            box = trim_margins(im)
            if not box:
                raise Unavailable("No safe margin crop on the development invoice")
            calls.append(
                read(
                    reader,
                    im,
                    1,
                    domain,
                    ["total"],
                    cfg.max_new_tokens,
                    box,
                    repeat=True,
                    selection="smoke_crop",
                    mode=cfg.decoding_mode,
                )
            )
        result = decide(doc.digest, domain, calls, provenance(cfg, "B3"))
        runs.append(
            dict(
                id=c["id"],
                input_sha256=doc.digest,
                domain=domain,
                fresh_ms=round((time.monotonic() - started) * 1000),
                decision=result.status,
                reads=[r.model_dump() for r in calls],
            )
        )
    report = dict(
        schema_version=2,
        success=False,
        run_id=cfg.experiment_fingerprint,
        invocation_id=cfg.execution.invocation_id,
        code=cfg.repo_ref,
        model=cfg.model_revision,
        precision=cfg.precision,
        decoding_mode=cfg.decoding_mode,
        protocol=cfg.protocol,
        load_ms=load_ms,
        examples=runs,
        peak_bytes=torch.cuda.max_memory_allocated(),
        queue_ms=None,
        estimate_minutes=None,
    )
    reason = check(report, plan, cfg)
    report.update(success=reason is None, reason=reason)
    if not reason:
        # B0 shared, B1 and B4 replay. Allow each of B2 and B3 a full page per repeat.
        per_domain = {x["domain"]: x["reads"][0]["elapsed_ms"] for x in runs}
        ms = sum(len(c["images"]) * per_domain[c["domain"]] for c in plan)
        report["measured_output_tokens"] = {
            x["domain"]: x["reads"][0]["output_tokens"] for x in runs
        }
        report["max_benchmark_calls"] = sum(len(c["images"]) for c in plan) * (
            1 + 2 * cfg.per_page_additional_reads
        )
        report["estimate_minutes"] = round(
            (3 * load_ms + 1.2 * ms * (1 + 2 * cfg.per_page_additional_reads)) / 60000,
            2,
        )
        report["estimate_basis"] = (
            "Two fresh page calls, shared first pass, both reread arms at full cost, 20% allowance and three loads"
        )
    save(out / "reports/smoke.json", report)
    if reason:
        raise Unavailable("Smoke blocked - " + reason)
