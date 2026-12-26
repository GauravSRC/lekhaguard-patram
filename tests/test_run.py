import copy
import json

import nbformat
import pytest
from lekhaguard.experiment import (
    DEFAULT,
    Budget,
    Unavailable,
    dispatch,
    fingerprint,
    freeze,
    guard_test,
    load,
    validate,
)
from lekhaguard.patram import load_reader
from lekhaguard.score import summary


def cfg(tmp_path):
    c = copy.deepcopy(DEFAULT)
    c.update(
        output_dir=str(tmp_path),
        cache_dir=str(tmp_path / "cache"),
        execution=dict(stage="test", run_locked_test=False, invocation_id="a"),
    )
    c["experiment_fingerprint"] = fingerprint(c)
    return c


def test_fingerprint_and_guard(tmp_path):
    c = cfg(tmp_path)
    validated = validate(c, "test")
    with pytest.raises(Unavailable, match="authorization"):
        guard_test(tmp_path, [], [], validated)
    c["execution"]["run_locked_test"] = True
    with pytest.raises(Unavailable, match="frozen"):
        guard_test(tmp_path, [], [], validate(c, "test"))
    c["precision"] = "fp16"
    with pytest.raises(ValueError):
        validate(c, "test")
    p = tmp_path / "locked"
    freeze(p, {"foo": 1})
    with pytest.raises(ValueError):
        freeze(p, {"foo": 2})
    assert load(p) == {"foo": 1}


def test_status_and_timeout(tmp_path, monkeypatch):
    c = cfg(tmp_path)
    freeze(tmp_path / "elapsed.json", dict(seconds=480 * 60))
    assert dispatch(c, "test") == "partial"
    with pytest.raises(ValueError):
        dispatch(c, "test")
    assert load(tmp_path / "stage_status/test.json")["invocation_id"] == "a"
    c["execution"]["invocation_id"] = "b"
    c["experiment_fingerprint"] = "stale"
    assert dispatch(c, "test") == "failed"
    assert (tmp_path / "stage_status/history/test/a.json").exists()
    b = Budget(tmp_path, 481)
    b.stop()
    with pytest.raises(TimeoutError):
        b.tick()
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setattr("huggingface_hub.get_token", lambda: None)
    with pytest.raises(Unavailable):
        load_reader("bf16")


def test_denominators():
    plan = [
        dict(
            id=str(i),
            source="paired",
            domain="receipt",
            gold={"total": "4.00"},
            stress="cord",
        )
        for i in range(3)
    ]
    assert summary(plan, {})["accuracy"] is None
    doc = dict(
        fields=[dict(key="total", normalized="4.00", status="accept")],
        reads=[],
        status="accept",
    )
    records = {"0": dict(result=doc, failed=False), "1": dict(result=doc, failed=False)}
    s = summary(plan, records)
    assert (
        s["unattempted"] == 1 and s["planned_coverage"] == 2 / 3 and s["coverage"] == 1
    )
    assert s["accepted_sources"] == 1 and s["upper_error95_by_source"] == 0.95
    assert summary(plan, {"0": {"failed": True}})["abstain"] == 0


def test_notebook():
    nb = nbformat.read("notebooks/patram_kaggle.ipynb", as_version=4)
    nbformat.validate(nb)
    for cell in nb.cells:
        if cell.cell_type == "code":
            assert not cell.outputs and cell.execution_count is None
            compile(cell.source, "notebook", "exec")
    env = dict(
        current_sha=DEFAULT["repo_ref"],
        OUTPUT_DIR=DEFAULT["output_dir"],
        CACHE_DIR=DEFAULT["cache_dir"],
    )
    env.update(json=json, plan=DEFAULT.copy(), plan_hash=fingerprint)
    exec(nb.cells[2].source, env)
    assert env["REPO_REF"]=="IMPLEMENTATION_SHA"
    env["resolved_model_sha"] = env["MODEL_REVISION"]
    exec(nb.cells[12].source.split("if CONFIG_PATH.exists()")[0], env)
    assert env["CONFIG"]["experiment_fingerprint"] == fingerprint(DEFAULT)
