"""Read-only verification of a private Kaggle handoff. Never execute uploaded code."""

import argparse
import json
from pathlib import Path
import re
from zipfile import ZipFile

from import_kaggle_results import inspect_zip, receipt, require, verify
from lekhaguard.experiment import fingerprint
from lekhaguard.data import stable


def check(evidence, private, notebook):
    require(notebook.stat().st_size <= 25_000_000, "Notebook exceeds inspection limit")
    cells = json.loads(notebook.read_bytes())["cells"]
    outputs = "\n".join(
        "".join(o.get("text", [])) for c in cells for o in c.get("outputs", [])
    )
    with ZipFile(evidence) as e, ZipFile(private) as d:
        inspect_zip(e)
        files = d.infolist()
        names = {i.filename.casefold() for i in files}
        require(
            len(names) == len(files) <= 5000
            and sum(i.file_size for i in files) < 100_000_000
            and all(
                i.orig_filename == i.filename
                and re.fullmatch(
                    r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.(?:json|png)", i.filename
                )
                and i.file_size < 10_000_000
                and not i.flag_bits & 1
                and (i.external_attr >> 16) & 0o170000 != 0o120000
                for i in files
            ),
            "Unsafe diagnostics archive",
        )
        receipt(e)
        require(e.testzip() is None and d.testzip() is None, "Invalid ZIP CRC")
        shared = set(e.namelist()) & set(d.namelist())
        require(
            {"experiment.json", "stage_status/export.json"} <= shared
            and all(e.read(n) == d.read(n) for n in shared),
            "Mismatched exports",
        )
        exp = json.loads(e.read("experiment.json"))
        manifest = json.loads(e.read("manifest.json"))
        require(
            fingerprint(exp)
            == exp["experiment_fingerprint"]
            == manifest["experiment_fingerprint"]
            and stable(json.loads(e.read("splits.json"))) == manifest["plan_hash"]
            and stable(
                [json.loads(line) for line in e.read("predictions.jsonl").splitlines()]
            )
            == manifest["predictions_hash"],
            "Evidence identity or manifest mismatch",
        )
        require(
            exp["experiment_fingerprint"] in outputs and exp["repo_ref"] in outputs,
            "Different notebook run",
        )
        for stage in ("probe", "smoke", "export"):
            key = f"stage_status/{stage}.json"
            if key in e.namelist():
                status = json.loads(e.read(key))
                require(
                    status["invocation_id"] in outputs
                    and status["experiment_fingerprint"]
                    == exp["experiment_fingerprint"],
                    "Notebook invocation differs",
                )
        print(
            "Archive receipts, manifests, paired files and notebook invocation IDs agree."
        )
        complete = (
            "test_lock.json" in e.namelist()
            and json.loads(e.read("stage_status/export.json"))["status"] == "completed"
        )
    if complete:
        verify(evidence, exp["repo_ref"], exp["precision"])
        print("Strict replay passed. Publication is a separate operation.")
    else:
        print("Partial diagnostic evidence only. No results imported.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for arg in ("evidence", "private", "notebook"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    check(args.evidence, args.private, args.notebook)
