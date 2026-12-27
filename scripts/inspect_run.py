"""Read-only diagnostics for legacy and current evidence. Never publish or extract."""

import argparse
import json
import zipfile
from pathlib import Path
from hashlib import sha256

from import_kaggle_results import inspect_zip, receipt
from lekhaguard.data import stable
from lekhaguard.diagnostics import clean


def inspect(path):
    with zipfile.ZipFile(path) as z:
        if path.name.startswith("lekhaguard_diagnostics") and path.suffix == ".zip":
            if (
                len(z.infolist()) > 5000
                or sum(i.file_size for i in z.infolist()) > 100_000_000
            ):
                raise ValueError("Excessive diagnostic archive")
            if len(z.namelist()) != len(set(z.namelist())):
                raise ValueError("Repeated diagnostic members")
        else:
            inspect_zip(z)
        if "receipt.json" in z.namelist():
            receipt(z)

        def get(name):
            if name not in z.namelist():
                return {}
            return json.loads(z.read(name))

        exp = get("experiment.json")
        pre = get("reports/preflight.json")
        smoke = get("reports/smoke.json")
        manifest = get("manifest.json")
        plan = get("splits.json")
        rows = (
            [json.loads(s) for s in z.read("predictions.jsonl").splitlines()]
            if "predictions.jsonl" in z.namelist()
            else []
        )
        if manifest and (
            stable(plan) != manifest["plan_hash"]
            or stable(rows) != manifest["predictions_hash"]
        ):
            raise ValueError("Unexpected evidence hashes")
        return dict(
            diagnostic_only=True,
            archive=sha256(path.read_bytes()).hexdigest(),
            code=clean(exp.get("repo_ref")),
            model=clean(exp.get("model_revision")),
            precision=clean(exp.get("precision")),
            stages={
                k: clean(get("stage_status/" + k + ".json").get("status", "not_run"))
                for k in (
                    "preflight",
                    "prepare",
                    "probe",
                    "smoke",
                    "develop",
                    "calibrate",
                    "test",
                    "report",
                    "export",
                )
            },
            device=clean(pre.get("device")),
            loaded=pre.get("adapter_loaded") is True,
            peak=pre.get("peak_bytes"),
            planned=len(plan),
            attempted=len({r["id"] for r in rows}),
            probe_calls=len(get("reports/probe.json").get("rows", [])),
            probe_reason=clean(get("reports/probe.json").get("reason", "")),
            smoke_success=smoke.get("success") is True,
            reason=clean(smoke.get("reason", "")),
            calls=[
                dict(
                    phase=clean(r.get("failure_phase", "legacy")),
                    error=clean(r.get("error")),
                    tokens=r.get("output_tokens"),
                    crop=bool(r["crop"]),
                )
                for ex in smoke.get("examples", [])
                for r in ex["reads"]
            ],
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    print(json.dumps(inspect(ap.parse_args().zip), indent=2))
