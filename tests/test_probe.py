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
