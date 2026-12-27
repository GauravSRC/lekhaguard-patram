"""CPU simulations only. No Patram predictions or fitted thresholds."""

from types import SimpleNamespace
import json
import pytest
from PIL import Image

from lekhaguard import diagnostics, probe, wire
from lekhaguard.contracts import KEYS
from lekhaguard.data import load
from lekhaguard.patram import Generation, Unavailable
from lekhaguard.policy import read


def test_protocol_pairs_controls_and_private_answers(tmp_path):
    seen = []
    plan = [
        dict(
            id=str(i),
            layout=i,
            domain="invoice",
            images=[i],
            stress="clean",
            split="development",
            gold={"invoice_id": "ZX-12"},
        )
        for i in range(3)
    ]
    cfg = SimpleNamespace(
        precision="nf4_fp16",
        execution=SimpleNamespace(invocation_id="i"),
        experiment_fingerprint="r",
        decoding_mode=wire.GRAMMAR,
        max_new_tokens=1024,
    )

    def document(folder, ids):
        return SimpleNamespace(pages=[Image.new("RGB", (30, 30), (ids[0], 0, 0))])

    class Script:
        echo = False

        def generate(self, im, q, limit):
            seen.append((im.tobytes(), str(q), q.mode))
            blank = im.getpixel((0, 0))[0] == 255
            if q.version == wire.PLAIN:
                return Generation(
                    "unclear" if blank and not self.echo else "ZX-12", 4, 4
                )
            pairs = {k: "unclear" for k in q.targets}
            if not blank and q.version == wire.COMPACT:
                pairs["invoice_id"] = "Invoice: ZX-12"
            return Generation(json.dumps(dict(kind="invoice", **pairs)), 10, 20)

    def run(inv):
        token = diagnostics.start(tmp_path, {}, "probe", inv)
        try:
            probe.execute(
                tmp_path,
                None,
                plan,
                cfg,
                SimpleNamespace(tick=lambda: None),
                lambda _: Script(),
                document,
                {},
            )
        finally:
            diagnostics.stop(token)

    run("i")
    assert len(seen) == 12
    for i in (1, 3, 5):
        assert seen[i][:2] == seen[i + 1][:2] and seen[i][2] != seen[i + 1][2]
    private = tmp_path / "diagnostics/probe/i/reads"
    assert len(list(private.glob("*.json"))) == 12
    assert "unclear" in load(private / "05.json")["final_answer"]
    report = load(tmp_path / "reports/probe.json")
    assert "ZX-12" not in str(report) and probe.check(report, plan, cfg) is None
    Script.echo = True
    with pytest.raises(Unavailable, match="plain_blank"):
        run("ii")


def test_strict_compact_decode(tmp_path):
    im = Image.new("RGB", (80, 80))
    q = wire.compact(KEYS["receipt"], "receipt", mode=wire.FREE)
    payload = '{"kind":"receipt","subtotal":null,"total":"Total: 1,500"}'

    def attempt(text, truncated=False):
        return read(
            SimpleNamespace(generate=lambda *a: Generation(text, 3, 9, truncated)),
            im,
            1,
            "receipt",
            q.targets,
            128,
            request=q,
        )

    fence = chr(96) * 3
    assert (
        attempt(fence + "json\n" + payload + "\n" + fence).answer.fields["total"].value
        == "1,500"
    )
    for text in (
        payload[:-1],
        payload + payload,
        payload.replace('"subtotal"', '"total"'),
        payload.replace("1,500", "15: 30"),
    ):
        assert attempt(text).error
    assert attempt(payload, True).error == "truncated"
    token = diagnostics.start(tmp_path, {}, "smoke", "s")
    try:
        for text in (
            "<think>private</think>" + payload,
            "https://test.invalid/?signature=secret",
            "hf_private",
        ):
            assert attempt(text).error
    finally:
        diagnostics.stop(token)
    assert all(
        load(p)["final_answer"] is None
        for p in (tmp_path / "diagnostics/smoke/s/reads").glob("*.json")
    )


def test_dispatch_probe_smoke_and_private_export(monkeypatch, tmp_path):
    from lekhaguard import experiment as ex
    from lekhaguard.data import save, stable
    import sys
    import zipfile
    from PIL import ImageDraw
    from import_kaggle_results import receipt, verify

    class Stub:
        modes = []

        def generate(self, image, q, limit):
            self.modes.append(q.mode)
            blank = image.getextrema()[0][0] == 255
            if q.version == wire.PLAIN:
                return Generation("unclear" if blank else "ZX-12", 5, 4)
            fields = dict.fromkeys(q.targets)
            if not blank:
                fields.update(
                    {
                        k: v
                        for k, v in [
                            ("invoice_id", "Invoice: ZX-12"),
                            ("total", "Total: 12"),
                        ]
                        if k in q.targets
                    }
                )
            return Generation(
                json.dumps(
                    dict(kind="receipt" if len(q.targets) == 2 else "invoice", **fields)
                ),
                20,
                15,
                generation_ms=1,
            )

    def document(folder, images):
        im = Image.new("RGB", (600, 800), "white")
        ImageDraw.Draw(im).rectangle((35, 46, 500, 710), outline="black")
        return SimpleNamespace(pages=[im], digest=stable(images))

    stub = Stub()
    monkeypatch.setattr(ex, "load_reader", lambda _: stub)
    monkeypatch.setattr(ex, "gate", lambda _: None)
    monkeypatch.setattr(ex, "document", document)
    monkeypatch.setitem(
        sys.modules,
        "torch",
        SimpleNamespace(cuda=SimpleNamespace(max_memory_allocated=lambda: 123)),
    )
    plan = [
        dict(
            id=str(i),
            source=str(i),
            domain="invoice" if i < 3 else "receipt",
            stress="clean" if i < 3 else "cord",
            images=[str(i)],
            split="development",
            layout=i,
            gold={
                "invoice_id": "ZX-12",
                "total": "12.00",
                "date": "2000-01-01",
                "supplier": "Test",
            },
        )
        for i in range(4)
    ]
    c = dict(ex.DEFAULT, decoding_mode=wire.FREE, output_dir=str(tmp_path))
    run = c["experiment_fingerprint"] = ex.fingerprint(c)
    assert (
        ex.fingerprint(dict(c, profile="full"))
        == run
        != ex.fingerprint(dict(c, decoding_mode=wire.GRAMMAR))
    )
    save(tmp_path / "splits.json", plan)
    save(tmp_path / "split_lock.json", dict(hash=stable(plan), run=run))
    for i, stage in enumerate(["probe", "smoke", "probe", "smoke", "export"]):
        c["execution"] = dict(
            stage=stage, invocation_id=f"trial{i}", run_locked_test=False
        )
        assert ex.dispatch(c, stage) == (
            "partial" if stage == "export" else "completed"
        )
    assert len(stub.modes) == 15 and stub.modes[-3:] == [wire.FREE] * 3
    path = tmp_path / "exports/lekhaguard_evidence.zip"
    with zipfile.ZipFile(path) as z:
        receipt(z)
        assert not any(
            "diagnostics" in name or b'"final_answer"' in z.read(name)
            for name in z.namelist()
        )
        assert not z.read("predictions.jsonl")
    with zipfile.ZipFile(path.with_name("lekhaguard_diagnostics.zip")) as z:
        assert (
            len(
                [
                    name
                    for name in z.namelist()
                    if "/reads/" in name and name.endswith(".json")
                ]
            )
            == 15
        )
        assert any(name.endswith(".png") for name in z.namelist())
    with pytest.raises(ValueError, match="incomplete"):
        verify(path, c["repo_ref"], c["precision"])
