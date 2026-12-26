"""Exercise the actual notebook cells. Only the Git transport is redirected to the local repo."""

import json
import subprocess
import sys
import time
import zipfile

import pytest
from lekhaguard.experiment import ROOT, fingerprint


@pytest.fixture
def notebook(tmp_path, monkeypatch):
    cells = json.loads(
        (ROOT / "notebooks/patram_kaggle.ipynb").read_text(encoding="utf-8")
    )["cells"]
    state = {
        "root": tmp_path,
        "CACHE_DIR": tmp_path / "cache",
        "runtime_before_install": {},
        "sys": sys,
        "time": time,
        "redact": str,
    }

    def section(n):
        code = "".join(cells[n * 2]["source"]).replace(
            'Path("/kaggle/working")', "root"
        )
        exec(compile(code, f"section-{n}", "exec"), state)  # noqa: S102 - run the project's own notebook

        if n == 4:
            state["select_evidence"]({})

    section(1)
    # CI only checks out the latest commit. Use its immutable SHA and real Git operations.
    state["REPO_REF"] = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    state["resolved_model_sha"] = state["MODEL_REVISION"]
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "lekhaguard-src/python"))
    monkeypatch.delenv("HF_TOKEN", raising=False)
    transport = subprocess.run
    fetches = []

    def offline(args, **kwargs):
        if args[0] == "git" and "fetch" in args:
            args = list(args)
            fetches.append(args[-1])
            args[args.index("origin")] = str(ROOT)
        return transport(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", offline)
    return section, state, fetches


def test_recover_dirty_checkout_and_incompatible_outputs(notebook, tmp_path):
    section, state, fetches = notebook
    old = tmp_path / "outputs/lekhaguard"
    old.mkdir(parents=True)
    (old / "resolved_config.json").write_text('{"experiment_fingerprint":"blocked"}')
    (old / "notebook_budget.json").write_text('{"used_stage_seconds":12.1}')
    (old / "preflight.log").write_text("keep me")
    before = {p: p.read_bytes() for p in old.iterdir()}
    # A stopped initial fetch can leave a directory with an empty Git database.
    subprocess.run(
        ["git", "init", "--quiet", str(tmp_path / "lekhaguard-src")], check=True
    )
    section(4)
    checkout = state["REPO_DIR"]
    output = state["OUTPUT_DIR"]
    assert output != old
    assert (
        state["read_record"](output / "notebook_budget.json")["used_stage_seconds"]
        == 12.1
    )
    section(4)  # An interruption before dependency installation must be recoverable.
    assert (state["REPO_DIR"], state["OUTPUT_DIR"]) == (checkout, output)
    section(6)
    assert state["EXPECTED_FINGERPRINT"] == fingerprint(state["CONFIG"])
    assert fetches == [state["REPO_REF"]]
    edits = checkout / "scripts/kaggle_runner.py"
    edits.write_text("# local change")
    state["PROFILE"] = "full"
    section(4)
    assert state["REPO_DIR"] != checkout and state["OUTPUT_DIR"] == output
    assert edits.read_text() == "# local change"
    assert state["clean_checkout"](state["REPO_DIR"])
    section(6)
    assert state["CONFIG"]["profile"] == "full"
    assert not state["CONFIG"]["execution"]["run_locked_test"]
    state["select_evidence"]({"torch": "new"})
    assert state["OUTPUT_DIR"] != output
    state["MAX_NEW_TOKENS"] += 1
    section(4)
    assert state["OUTPUT_DIR"] not in (old, output)
    assert len(fetches) == 2
    assert all(p.read_bytes() == data for p, data in before.items())


def test_blocked_preflight_and_partial_export(notebook):
    section, state, _ = notebook
    for n in [4, 6, 7]:
        section(n)
    out = state["OUTPUT_DIR"]
    # No runtime identity. GPU work must be blocked while evidence export stays available.
    section(8)
    assert state["preflight_status"] == "blocked"
    assert not (out / "stage_status/prepare.json").exists()
    section(9)
    assert state["smoke_status"] == "not_run"
    state["budget_state"]["used_stage_seconds"] = state["MAX_GPU_MINUTES"] * 60
    section(8)
    assert state["journal"][-1]["reason"] == "notebook_wall_time_budget_exhausted"
    section(12)
    with zipfile.ZipFile(out / "exports/lekhaguard_evidence.zip") as evidence:
        assert evidence.testzip() is None
        assert (
            json.loads(evidence.read("receipt.json"))["export"]["invocation_id"]
            == state["CONFIG"]["execution"]["invocation_id"]
        )
        assert (
            json.loads(evidence.read("stage_status/preflight.json"))["status"]
            == "blocked"
        )
        assert "resolved_config.json" not in evidence.namelist()
    assert (
        state["read_record"](out / "experiment.json")["experiment_fingerprint"]
        == state["EXPECTED_FINGERPRINT"]
    )
    section(4)
    assert state["OUTPUT_DIR"] == out
    # A copied fingerprint alone cannot make a modified experiment safe to resume.
    changed = state["read_record"](out / "experiment.json")
    changed["seed"] += 1
    (out / "experiment.json").write_text(json.dumps(changed))
    section(4)
    assert state["OUTPUT_DIR"] != out
