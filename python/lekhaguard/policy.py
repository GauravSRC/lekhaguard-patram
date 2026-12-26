import json
import re
from datetime import datetime
from decimal import Decimal
from time import perf_counter

from .contracts import KEYS, MONEY, REQUIRED, Answer, Check, FieldResult, Read, Result
from .patram import Unavailable, prompt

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
    reader, image, page, domain, keys, max_tokens, crop=None, raw=None, repeat=False
):
    if crop:
        x, y, w, h = crop
        if not (0 <= x < w <= image.width and 0 <= y < h <= image.height):
            raise ValueError("crop_bounds")
        image = image.crop(tuple(crop))
    r = Read(
        page=page,
        crop=crop,
        targets=list(keys),
        pixels=image.width * image.height,
        elapsed_ms=0,
    )
    start = perf_counter()
    try:
        question = prompt(keys, domain, bool(crop))
        if repeat:
            question = (
                "Match each candidate to the printed label before copying it. "
                + question
            )
        out = reader.generate(image, question, max_tokens)
        r.input_tokens, r.output_tokens = out.input_tokens, out.output_tokens
        if raw is not None and not re.search(
            r"<think|chain.of.thought|reasoning", out.text, re.I
        ):
            raw.append(out.text)
        if out.truncated:
            r.error = "truncated"
        else:
            a = Answer.model_validate(json.loads(out.text, object_pairs_hook=unique))
            if set(a.fields) != set(keys):
                raise ValueError("wrong keys")
            r.answer = a
    except (Unavailable, TimeoutError):
        raise
    except (TypeError, ValueError):
        r.error = "malformed_json"
    except Exception:
        r.error = "provider_failure"
    r.elapsed_ms = getattr(reader, "last_ms", round((perf_counter() - start) * 1000))
    return r


def decide(digest, domain, reads, prov):
    simple = prov.arm == "B0"
    required = list(REQUIRED[domain])
    fields = []
    for k in KEYS[domain]:
        relevant = [r for r in reads if k in r.targets]
        obs = [
            (r, r.answer.fields[k])
            for r in relevant
            if r.answer and r.answer.fields[k].value
        ]
        chosen, o = obs[0] if obs else (relevant[0], None)
        raw = o.value if o else None
        value = normalize(k, raw, domain)
        values = {normalize(k, a.value, domain) for r, a in obs}
        reasons = []
        if not o:
            reasons.append("missing_answer")
        elif value is None:
            reasons.append("invalid_format")
        if len(values) > 1:
            reasons.append("contradictory_values")
        if any(a.ambiguous for _, a in obs):
            reasons.append("ambiguous_read")
        unsupported = any(
            r.answer and r.answer.kind not in (domain, "unclear") and not r.crop
            for r in reads
        )
        if unsupported:
            reasons.append("wrong_document")
        if any(
            r.answer and r.answer.kind == "unclear" and not r.crop for r in relevant
        ):
            reasons.append("unclear_document")
        if any(
            not re.search(LABELS[k], a.label.strip(), re.I)
            or re.search(BAD.get(k, r"(?!)"), a.label, re.I)
            for _, a in obs
        ):
            reasons.append("ambiguous_label")
        if any(
            re.search(
                r"\b(ignore (?:previous |all )?instructions|approve every|disregard previous|system prompt)\b",
                a.context + " " + a.label + " " + a.value,
                re.I,
            )
            for _, a in obs
        ):
            reasons.append("instruction_in_evidence")
        if any(a.value not in a.context for _, a in obs):
            reasons.append("missing_context")
        reasons += sorted({r.error for r in relevant if r.error})
        crop = next(
            (r.crop for r in relevant if r.crop and r.page == chosen.page), None
        )
        if (
            len(relevant) > 1
            and o
            and any(
                r.page == chosen.page and r.answer and not r.answer.fields[k].value
                for r in relevant
            )
        ):
            reasons.append("missing_on_repeat")
        # Candidates remain available even on a veto. Only a genuine missing value may be recovered.
        risk = 100 if reasons else (5 if len(obs) > 1 else 15 if k in MONEY else 20)
        if simple:
            status = "accept" if raw else "abstain"
        elif not o or unsupported:
            status = "abstain"
        elif reasons or risk > prov.threshold:
            status = "review"
        else:
            status = "accept"
        if not reasons:
            reasons = [
                "threshold"
                if status == "review"
                else "consistent_reads"
                if len(obs) > 1
                else "visible_value"
            ]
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
                evidence_type="context_band" if crop and o else "page" if o else "none",
                limitations="Band is the actual re-read area, not a verified box."
                if crop
                else "Page context only. No verified box.",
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
                alternatives=list(dict.fromkeys(a.value for _, a in obs)),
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
        schema_version=1,
        input_sha256=digest,
        domain=domain,
        required=required,
        status=status,
        business=checks,
        fields=fields,
        reads=reads,
        provenance=prov,
    )


def bands(page, image, domain, first, prov):
    # Calibration changes acceptance only. Keep the read plan identical to offline B3.
    one = decide("0" * 64, domain, [first], prov.model_copy(update={"threshold": 99}))
    groups = [
        ("supplier", "invoice_id", "date", "currency"),
        ("total", "subtotal", "tax", "discount"),
    ]
    ranked = []
    for i, g in enumerate(groups):
        candidates = [
            f
            for f in one.fields
            if f.key in g
            and (f.status != "accept" or (i and one.business[0].status == "fail"))
        ]
        if not candidates:
            continue
        score = max(
            f.risk + 200 * (f.key in one.required) + 50 * (f.raw is not None)
            for f in candidates
        )
        box = [
            0,
            0 if not i else image.height * 35 // 100,
            image.width,
            image.height * 65 // 100 if not i else image.height,
        ]
        ranked.append((score, box, [k for k in g if k in KEYS[domain]]))
    return sorted(ranked, reverse=True)[: prov.per_page_additional_reads]


def infer(doc, reader, domain, prov, first=None, raw=None, checkpoint=None):
    reads = []
    for page, im in enumerate(doc.pages, 1):
        base = (
            first[page - 1]
            if first
            else read(
                reader, im, page, domain, KEYS[domain], prov.max_new_tokens, raw=raw
            )
        )
        reads.append(base)
        if prov.arm == "B2":
            plans = [(0, None, KEYS[domain])] * prov.per_page_additional_reads
        elif prov.arm in ("B3", "B4"):
            plans = bands(page, im, domain, base, prov)
        else:
            plans = []
        for _, box, keys in plans:
            reads.append(
                read(
                    reader, im, page, domain, keys, prov.max_new_tokens, box, raw, True
                )
            )
        if checkpoint:
            checkpoint(page, reads)
    return decide(doc.digest, domain, reads, prov)
