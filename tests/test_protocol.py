"""Deterministic fixtures with no model, weights or benchmark claims."""

import json
import zipfile
from types import SimpleNamespace
import pytest
from PIL import Image, ImageDraw

from lekhaguard import diagnostics as diag
from lekhaguard.contracts import KEYS
from lekhaguard.data import stable
from lekhaguard.experiment import (
    DEFAULT,
    dispatch,
    fingerprint,
    physical,
    measure,
    validate,
)
from lekhaguard.patram import Generation
from lekhaguard.policy import infer, read, trim_margins
from lekhaguard.score import calibration, summary
from lekhaguard.smoke import check
from import_kaggle_results import receipt
from test_core import D, P, Reader, output


def test_recovery_and_evidence():
    im = Image.new("RGB", (600, 800), "white")
    draw = ImageDraw.Draw(im)
    draw.rectangle((80, 22, 200, 45), fill="black")
    draw.rectangle((85, 620, 530, 695), fill="black")
    region = trim_margins(im)
    assert region[1] < 22 and region[3] > 695
    doc = SimpleNamespace(digest=D.digest, pages=[im])
    for value in [None, "bad"]:
        r = infer(doc, Reader(output({"total": value}), output()), "invoice", P)
        assert len(r.reads) == 2 and r.reads[1].crop == region
        assert r.fields[-1].reasons == ["recovered_on_repeat"]
        assert r.fields[-1].primary_read == 1 and r.fields[-1].crop == region
        assert r.fields[-1].status == "accept" and r.fields[-1].risk == 30
        assert r.fields[4].primary_read == 0 and r.fields[4].crop is None
    r = infer(doc, Reader(output({"total": "104"}), output()), "invoice", P)
    assert r.fields[-1].raw == "104" and r.fields[-1].status == "review"
    assert r.fields[-1].crop is None and "contradictory_values" in r.fields[-1].reasons
    limited = P.model_copy(update={"threshold": 20})
    assert (
        infer(doc, Reader(output({"total": None}), output()), "invoice", limited)
        .fields[-1]
        .status
        == "review"
    )
    assert (
        infer(doc, Reader(output({"discount": None})), "invoice", P).status == "accept"
    )
    assert (
        infer(doc, Reader(output({"total": "unreadable"}), output()), "invoice", P)
        .fields[-1]
        .status
        != "accept"
    )
    cap = P.model_copy(update={"per_page_additional_reads": 0})
    assert len(infer(doc, Reader(output({"total": None})), "invoice", cap).reads) == 1


def test_error_categories_and_redaction(tmp_path, monkeypatch):
    class Bad:
        def generate(self, *args):
            raise TypeError(
                "Authorization: Bearer fake-secret https://example.test?signature=abc"
            )

    token = diag.start(tmp_path, DEFAULT, "smoke", "trial")
    try:
        for reader, error in [
            (Bad(), "provider_failure"),
            (Reader(Generation("{}", 2, 1)), "invalid_schema"),
            (Reader(Generation('{"x":', 2, 3)), "malformed_json"),
        ]:
            result = read(reader, D.pages[0], 1, "invoice", KEYS["invoice"], 256)
            assert result.error == error and not result.answer
        logs = [
            p.read_text() for p in (tmp_path / "diagnostics/smoke/trial").glob("*.json")
        ]
        assert len(logs) == 3 and not any(
            "fake-secret" in x or "signature=abc" in x for x in logs
        )
        assert {json.loads(x)["phase"] for x in logs} == {
            "generate",
            "json_parse",
            "schema_validation",
        }
    finally:
        diag.stop(token)


def test_nonvacuous_calibration_and_source_support():
    group = [
        dict(
            id=str(i),
            domain="receipt",
            split="calibration",
            source="same",
            stress="cord",
            gold={"total": "1.00"},
        )
        for i in range(12)
    ]
    assert calibration(group, [])["thresholds"]["receipt"]["B4"] == -1
    f = dict(key="total", risk=15, status="accept", normalized="1.00")
    doc = dict(fields=[f], reads=[], provenance=dict(arm="B4"), status="accept")
    rows = [dict(id=c["id"], arm="B4", failed=False, result=doc) for c in group]
    assert calibration(group, rows)["thresholds"]["receipt"]["B4"] == -1
    for c in group:
        c["source"] = c["id"]
    assert calibration(group, rows)["thresholds"]["receipt"]["B4"] == 15
    assert summary(group, {r["id"]: r for r in rows})["ci95"] is None
    group[0]["gold"]["total"] = "5.00"
    assert calibration(group, rows)["thresholds"]["receipt"]["B4"] == -1


def test_receipt_freshness(tmp_path):
    cfg = dict(DEFAULT, output_dir=str(tmp_path))
    cfg["experiment_fingerprint"] = fingerprint(cfg)
    for invocation in ("first", "second"):
        cfg.update(
            execution=dict(
                stage="export", run_locked_test=False, invocation_id=invocation
            )
        )
        assert dispatch(cfg, "export") == "partial"
        with zipfile.ZipFile(tmp_path / "exports/lekhaguard_evidence.zip") as z:
            receipt(z)
            assert (
                json.loads(z.read("receipt.json"))["export"]["invocation_id"]
                == invocation
            )
    with zipfile.ZipFile(tmp_path / "exports/lekhaguard_evidence.zip", "a") as z:
        z.writestr("extra.json", b"{}")
    with (
        zipfile.ZipFile(tmp_path / "exports/lekhaguard_evidence.zip") as z,
        pytest.raises(ValueError),
    ):
        receipt(z)


def test_physical_calls_and_null_smoke():
    c = dict(
        DEFAULT,
        execution=dict(stage="smoke", invocation_id="one", run_locked_test=False),
    )
    c["experiment_fingerprint"] = fingerprint(c)
    cfg = validate(c, "smoke")
    missing = output({key: None for key in KEYS["invoice"]})
    reader = Reader(missing, missing, missing)
    results = measure(D, "invoice", cfg, reader, {})
    assert len(reader.calls) == 3
    assert (
        physical([dict(arm=r.provenance.arm, result=r.model_dump()) for r in results])[
            "calls"
        ]
        == 3
    )
    plan = [
        dict(
            split="development",
            stress=k,
            domain=d,
            id=k,
            images=[k],
            gold=dict.fromkeys(KEYS[d], "A"),
        )
        for k, d in (("clean", "invoice"), ("cord", "receipt"))
    ]
    report = dict(
        run_id=cfg.experiment_fingerprint,
        code=cfg.repo_ref,
        model=cfg.model_revision,
        precision=cfg.precision,
        protocol=cfg.protocol,
        decoding_mode=cfg.decoding_mode,
        examples=[
            dict(
                id="clean",
                input_sha256=stable(["clean"]),
                reads=[r.model_dump() for r in results[2].reads],
            ),
            {},
        ],
    )
    assert check(report, plan, cfg) == "insufficient_invoice_signal"
