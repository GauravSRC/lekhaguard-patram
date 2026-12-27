import json
import re
from datetime import datetime
from decimal import Decimal
from time import perf_counter

from .contracts import KEYS, MONEY, REQUIRED, Check, FieldResult, Read, Result
from . import diagnostics as diag
from .wire import parse, compact, payload, PLAIN, COMPACT
from .patram import JournalMismatch
from PIL import ImageOps

LABELS = {
    "supplier": r"seller|supplier|from|vendor|supplied by",
    "invoice_id": r"invoice|bill|inv\.?|document no",
    "date": r"invoice date|issue date|issued|bill date|^date$",
    "total": r"grand total|net payable|invoice total|^total( amount)?$|total bayar|total harga|total belanja|jumlah",
    "subtotal": r"sub[ -]?total|taxable amount|bruto",
    "tax": r"tax|gst|ppn",
    "discount": r"discount|less|diskon",
    "currency": r"currency|curr|inr|₹|idr|usd|rp",
}
BAD = {
    "supplier": r"buyer|ship to|bill to|customer",
    "invoice_id": r"order|purchase|\bpo\b",
    "date": r"due|delivery|order",
    "total": r"cash|tender|change|balance|sub[ -]?total|original|previous|before|paid|tunai|kembali",
}


def money(s, domain="invoice"):
    s = re.sub(r"^(?:₹|INR|USD|IDR|Rp\.?)\s*", "", s.strip(), flags=re.I)
    if domain == "receipt":
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+\.\d{1,2}", s):
            s = s.replace(",", "").replace(".", ",")
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?", s):
            raise ValueError("invalid_idr")
        s = s.replace(".", "").replace(",", ".")
    elif not re.fullmatch(
        r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?", s
    ):
        raise ValueError("invalid_amount")
    if len(s) > 20 or not s.isascii():
        raise ValueError("invalid_amount")
    return Decimal(s.replace(",", ""))


def normalize(k, v, domain):
    if not v or not v.strip():
        return None
    s = v.strip()
    try:
        if k in MONEY:
            return format(money(s, domain), ".2f")
        if k == "date":
            return (
                datetime.strptime(s, "%Y-%m-%d" if "-" in s else "%d/%m/%Y")
                .date()
                .isoformat()
            )
        if k == "invoice_id" and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9./_-]{1,59}", s
        ):
            return None
        if k == "currency":
            return {"₹": "INR", "INR": "INR", "USD": "USD", "IDR": "IDR"}.get(s.upper())
        return " ".join(s.split())
    except ValueError:
        return None


def business(vals):
    keys = ("subtotal", "discount", "tax", "total")
    status = "unknown"
    if all(vals.get(k) != None for k in keys):
        s, d, t, g = [Decimal(vals[k]) for k in keys]
        status = "pass" if abs(s - d + t - g) <= Decimal("0.01") else "fail"
    return [Check(name="printed_arithmetic", status=status)]


def unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate")
        obj[k] = v
    return obj


def read(
    reader,
    image,
    page,
    domain,
    keys,
    max_tokens,
    crop=None,
    raw=None,
    repeat=False,
    selection="initial",
    request=None,
    plain_answers=None,
    mode="lmfe-v1",
):
    size = list(image.size)
    if crop:
        x, y, right, bottom = crop
        if not (0 <= x < right <= image.width and 0 <= y < bottom <= image.height):
            raise ValueError("crop_bounds")
        image = image.crop(tuple(crop))
    r = Read(
        page=page,
        crop=crop,
        targets=list(keys),
        pixels=image.width * image.height,
        elapsed_ms=0,
        page_size=size,
        selection=selection,
        region="margin_trim"
        if crop
        else "uniform"
        if selection == "uniform"
        else "full_fallback"
        if repeat
        else "page",
    )
    start = perf_counter()
    phase = "generate"
    excerpt = out = None
    request = request or compact(keys, domain, bool(crop), repeat, mode)
    try:
        out = reader.generate(image, request, max_tokens)
        r.input_tokens, r.output_tokens = out.input_tokens, out.output_tokens
        r.preprocessing_ms, r.generation_ms, r.decode_ms = (
            out.preprocessing_ms,
            out.generation_ms,
            out.decode_ms,
        )
        phase = "suffix_decode"
        if out.truncated:
            r.error = "truncated"
            raise ValueError("token_limit_without_eos")
        if diag.HIDDEN.search(out.text) or diag.SENSITIVE.search(out.text):
            raise ValueError("non_answer_text")
        if not out.text:
            raise ValueError("empty_suffix")
        if request.version == PLAIN:
            plain_answers.append(out.text)
        else:
            phase = "json_parse"
            excerpt = out.text
            obj = json.loads(
                payload(out.text) if request.version == COMPACT else out.text,
                object_pairs_hook=unique,
                parse_constant=lambda _: (_ for _ in ()).throw(
                    ValueError("non_finite")
                ),
            )
            phase = "schema_validation"
            r.answer = parse(obj, keys, request.version)
    except (JournalMismatch, TimeoutError):
        raise
    except Exception as exc:
        batch = getattr(getattr(reader, "reader", reader), "last_tensors", None)
        r.failure_phase = diag.record(phase, exc, batch=batch, excerpt=excerpt)
        r.exception = type(exc).__name__
        r.error = r.error or {
            "json_parse": "malformed_json",
            "schema_validation": "invalid_schema",
            "suffix_decode": "decode_failure",
        }.get(r.failure_phase, "provider_failure")
    engine = getattr(reader, "reader", reader)
    r.elapsed_ms = getattr(reader, "last_ms", round((perf_counter() - start) * 1000))
    diag.capture(
        engine,
        image,
        request,
        max_tokens,
        r,
        out,
        [k for k in keys if r.answer and observation(r, k, domain) == "valid"],
    )
    if hasattr(engine, "last_tensors"):
        engine.last_tensors = None
    return r


def observation(r, k, domain):
    if r.error:
        return r.error
    if not r.answer or r.answer.kind not in (domain, "unclear"):
        return "wrong_document"
    a = r.answer.fields[k]
    if a.ambiguous or (
        a.value
        and a.value.strip().lower()
        in {"unclear", "unknown", "illegible", "unreadable", "?", "n/a", "null"}
    ):
        return "unreadable"
    if not a.value:
        return "absent"
    return "valid" if normalize(k, a.value, domain) else "invalid_format"


def decide(digest, domain, reads, prov):
    with diag.phase("decision"):
        return _decide(digest, domain, reads, prov)


def _decide(digest, domain, reads, prov):
    simple = prov.arm == "B0"
    required = list(REQUIRED[domain])
    fields = []
    for page in {r.page for r in reads}:
        per_page = [r for r in reads if r.page == page]
        if (
            len(per_page) > 1 + prov.per_page_additional_reads
            or per_page[0].crop
            or set(per_page[0].targets) != set(KEYS[domain])
        ):
            raise ValueError("read_plan_or_cap")
    unsupported = any(
        r.answer and r.answer.kind not in (domain, "unclear") for r in reads
    )
    unclear = any(r.answer and r.answer.kind == "unclear" and not r.crop for r in reads)
    for k in KEYS[domain]:
        relevant = [r for r in reads if k in r.targets]
        states = [observation(r, k, domain) for r in relevant]
        observations = [
            (r, r.answer.fields[k])
            for r in relevant
            if r.answer and r.answer.fields[k].value
        ]
        valid = [
            (r, a) for r, a in observations if observation(r, k, domain) == "valid"
        ]
        chosen, o = (valid or observations or [(relevant[0], None)])[0]
        raw = o.value if o else None
        value = normalize(k, raw, domain)
        values = {normalize(k, a.value, domain) for _, a in valid}
        reasons = []
        if not o:
            reasons.append("missing_answer" if k in required else "optional_absence")
        elif not valid:
            reasons.append("invalid_format" if not value else "unusable_candidate")
        if len(values) > 1:
            reasons.append("contradictory_values")
        if "unreadable" in states:
            reasons.append("ambiguous_read")
        if unsupported:
            reasons.append("wrong_document")
        if unclear:
            reasons.append("unclear_document")
        if any(
            not re.search(LABELS[k], a.label.strip(), re.I)
            or re.search(BAD.get(k, r"(?!)"), a.label, re.I)
            for _, a in observations
        ):
            reasons.append("ambiguous_label")
        if any(
            re.search(
                r"\b(ignore (?:previous |all )?instructions|approve every|disregard previous|system prompt)\b",
                a.context + " " + a.label + " " + a.value,
                re.I,
            )
            for _, a in observations
        ):
            reasons.append("instruction_in_evidence")
        reasons += sorted({r.error for r in relevant if r.error})
        idx = next(i for i, r in enumerate(relevant) if r is chosen)
        recovered = bool(
            valid
            and idx
            and any(
                r.page == chosen.page and state in ("absent", "invalid_format")
                for r, state in zip(relevant[:idx], states)
            )
        )
        if valid and any(
            r.page == chosen.page and state in ("absent", "invalid_format")
            for r, state in zip(relevant[idx + 1 :], states[idx + 1 :])
        ):
            reasons.append("missing_on_repeat")
        if valid and "invalid_format" in states and not recovered:
            reasons.append("invalid_format")
        risk = (
            100
            if reasons
            else 30
            if recovered
            else 5
            if len(valid) > 1
            else 15
            if k in MONEY
            else 20
        )
        if simple:
            status = "accept" if raw else "abstain"
        elif not o or unsupported:
            status = "abstain"
        else:
            status = "review" if reasons or risk > prov.threshold else "accept"
        if not reasons:
            reasons = [
                "recovered_on_repeat"
                if recovered
                else "consistent_reads"
                if len(valid) > 1
                else "visible_value"
            ]
            if status == "review":
                reasons.append(
                    "insufficient_calibration_evidence"
                    if prov.threshold < 0
                    else "threshold"
                )
        crop = chosen.crop if o else None
        fields.append(
            FieldResult(
                key=k,
                raw=raw,
                normalized=value,
                status=status,
                reasons=reasons,
                page=chosen.page,
                crop=crop,
                evidence=o.context if o else "",
                evidence_type="context_band" if crop else "page" if o else "none",
                limitations="Model label and value. Region shows the actual input, without verified localization.",
                checks=[
                    Check(
                        name="format",
                        status="unknown" if not o else "pass" if value else "fail",
                    ),
                    Check(
                        name="label",
                        status="unknown"
                        if not o
                        else "fail"
                        if "ambiguous_label" in reasons
                        else "pass",
                    ),
                ],
                reads=len(relevant),
                risk=risk,
                alternatives=list(dict.fromkeys(a.value for _, a in observations)),
                primary_read=next(i for i, r in enumerate(reads) if r is chosen)
                if o
                else None,
                observation_states=states,
                provenance=prov,
            )
        )
    checks = business({f.key: f.normalized for f in fields})
    states = {f.status for f in fields if f.key in required}
    status = (
        "abstain"
        if "abstain" in states
        else "review"
        if "review" in states or (not simple and checks[0].status == "fail")
        else "accept"
    )
    return Result(
        schema_version=2,
        input_sha256=digest,
        domain=domain,
        required=required,
        status=status,
        business=checks,
        fields=fields,
        reads=reads,
        provenance=prov,
    )


def trim_margins(image):
    # No semantic locator. Keep the bounding extent of all visible ink plus surrounding paper.
    gray = ImageOps.grayscale(image)
    if (
        min(
            gray.getpixel(p)
            for p in [
                (0, 0),
                (0, gray.height - 1),
                (gray.width - 1, 0),
                (gray.width - 1, gray.height - 1),
            ]
        )
        < 246
    ):
        return None
    box = gray.point(lambda x: 255 if x < 244 else 0).getbbox()
    if not box:
        return None
    l, t, r, b = box
    pad = max(12, round(min(gray.size) * 0.018))
    box = [
        max(0, l - pad),
        max(0, t - pad),
        min(gray.width, r + pad),
        min(gray.height, b + pad),
    ]
    area = (box[2] - box[0]) * (box[3] - box[1])
    return (
        box
        if 0.12 * gray.width * gray.height <= area <= 0.95 * gray.width * gray.height
        else None
    )


def bands(page, image, domain, first, prov):
    if not prov.per_page_additional_reads:
        return []
    one = decide("0" * 64, domain, [first], prov.model_copy(update={"threshold": 99}))
    if any("wrong_document" in f.reasons for f in one.fields):
        return []
    targets = {
        f.key
        for f in one.fields
        if f.status != "accept"
        and (f.key in one.required or f.raw or f.reasons != ["optional_absence"])
    }
    inconsistent = one.business[0].status == "fail"
    if inconsistent or targets & MONEY:
        targets.update(MONEY.intersection(KEYS[domain]))
    if not targets:
        return []
    reason = "arithmetic" if inconsistent else "uncertain_fields"
    # Exhausting a larger cap is unnecessary. All targets share one call.
    return [(reason, trim_margins(image), [k for k in KEYS[domain] if k in targets])]


def infer(doc, reader, domain, prov, first=None, raw=None, checkpoint=None):
    reads = []
    for page, im in enumerate(doc.pages, 1):
        base = (
            first[page - 1]
            if first
            else read(
                reader,
                im,
                page,
                domain,
                KEYS[domain],
                prov.max_new_tokens,
                raw=raw,
                mode=prov.decoding_mode,
            )
        )
        reads.append(base)
        if prov.arm == "B2":
            plans = [("uniform", None, KEYS[domain])] * prov.per_page_additional_reads
        elif prov.arm in ("B3", "B4"):
            plans = bands(page, im, domain, base, prov)
        else:
            plans = []
        for reason, box, keys in plans:
            reads.append(
                read(
                    reader,
                    im,
                    page,
                    domain,
                    keys,
                    prov.max_new_tokens,
                    box,
                    raw,
                    True,
                    reason,
                    mode=prov.decoding_mode,
                )
            )
        if checkpoint:
            checkpoint(page, reads)
    return decide(doc.digest, domain, reads, prov)
