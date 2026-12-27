"""Offline mock provider, isolated temp outputs only. No Kaggle claims."""

import json

from lekhaguard import experiment as exp
from lekhaguard.data import save, stable, synthetic
from lekhaguard.patram import Generation


def test_fake_checkpoint_and_shared_read_journal(tmp_path, monkeypatch):
    class Fake:
        calls = 0

        def generate(self, image, prompt, max_tokens):
            self.calls += 1
            fields = {k: None for k in prompt.targets}
            return Generation(json.dumps(dict(kind="invoice", **fields)), 20, 30)

    fake = Fake()
    monkeypatch.setattr(exp, "load_reader", lambda precision: fake)
    monkeypatch.setattr(exp, "gate", lambda cfg: None)
    monkeypatch.setattr(exp, "smoke_check", lambda *args: None)
    monkeypatch.setattr(exp.probe, "check", lambda *a: None)
    save(tmp_path / "reports/probe.json", dict(success=True))
    cache = tmp_path / "cache"
    gen = synthetic(cache / "images", 20261226)
    sample = []
    for split in ["development", "calibration", "test"]:
        case = next(gen)
        case["split"] = split
        sample.append(case)
        next(gen)
    c = {
        **exp.DEFAULT,
        "profile": "full",
        "cache_dir": str(cache),
        "output_dir": str(tmp_path),
    }
    c["experiment_fingerprint"] = exp.fingerprint(c)
    save(tmp_path / "splits.json", sample)
    save(
        tmp_path / "split_lock.json",
        dict(hash=stable(sample), run=c["experiment_fingerprint"]),
    )
    save(
        tmp_path / "reports/smoke.json",
        dict(run_id=c["experiment_fingerprint"], success=True),
    )
    for idx, (stage, expected) in enumerate(
        [
            ("develop", "completed"),
            ("calibrate", "completed"),
            ("test", "blocked"),
            ("test", "completed"),
            ("test", "completed"),
        ]
    ):
        c["execution"] = dict(
            stage=stage, invocation_id="test" + str(idx), run_locked_test=idx > 2
        )
        assert exp.dispatch(c, stage) == expected
    assert fake.calls == 9
    results = exp.collect(tmp_path, sample)
    assert len(results) == 15
    assert results[-1]["result"]["status"] == "abstain"
    lock = exp.load(tmp_path / "policy/locked_policy.json")
    lock["thresholds"]["invoice"]["B4"] = 42
    save(tmp_path / "policy/locked_policy.json", lock)
    c["execution"]["invocation_id"] = "tamper"
    assert exp.dispatch(c, "test") == "blocked"
    assert fake.calls == 9
