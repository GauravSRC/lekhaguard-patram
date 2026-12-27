import json
from hashlib import sha256
import subprocess
import zipfile

from lekhaguard.experiment import ROOT


def pack(name, files):
    dest = ROOT / "submission" / (name + ".zip")
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(set(files)):
            p = ROOT / rel
            if (
                p.is_symlink()
                or p.stat().st_size > 10_000_000
                or not p.resolve().is_relative_to(ROOT)
            ):
                raise ValueError(rel)
            if any(
                part
                in {
                    ".git",
                    "node_modules",
                    "outputs",
                    ".next",
                    ".local",
                    ".venv",
                    "__pycache__",
                }
                or (part.startswith(".env") and part != ".env.example")
                for part in p.parts
            ):
                raise ValueError(rel)
            if p.suffix in (".bin", ".pt", ".safetensors", ".zip", ".pem", ".key"):
                raise ValueError(rel)
            if rel == "submission/checks.json":
                # Whole-archive hashes are written to the sidecar after closing both ZIPs.
                checks = json.loads(p.read_bytes())
                checks.pop("bundles", None)
                z.writestr(rel, json.dumps(checks, indent=2))
            else:
                z.write(p, rel)
    assert dest.stat().st_size < 50_000_000
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
    print(name, len(files), dest.stat().st_size)


if __name__ == "__main__":
    tracked = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .strip("\0")
        .split("\0")
    )
    pack("lekhaguard-source", [x for x in tracked if not x.startswith("submission/")])
    pack(
        "lekhaguard-evidence",
        [
            x
            for x in tracked
            if x.startswith(
                (
                    "submission/screenshots/",
                    "configs/",
                    "docs/",
                    "apps/web/public/evidence/",
                    "apps/web/app/generated/reports.json",
                    "apps/web/app/generated/preflight.json",
                    "apps/web/app/generated/legacy-smoke.json",
                    "apps/web/app/generated/development.json",
                    "scripts/replay_smoke.py",
                    "evidence/",
                    "scripts/pilot.py",
                    "submission/LekhaGuard.en.srt",
                    "submission/screenshots.md",
                    "scripts/smoke.py",
                    "scripts/check_incoming.py",
                    "notebooks/patram_kaggle.ipynb",
                    "scripts/export_notebook.py",
                    "README.md",
                    "apps/web/public/sample-invoice.png",
                    "scripts/evaluate.py",
                    "scripts/kaggle_runner.py",
                    "scripts/inspect_run.py",
                    "scripts/import_kaggle_results.py",
                    "python/lekhaguard/",
                    "requirements/kaggle.txt",
                    "pyproject.toml",
                    "MANUAL_STEPS.md",
                    "PROJECT_STATUS.md",
                    "submission/demo_script.md",
                    "submission/feedback.md",
                    "submission/checks.json",
                )
            )
        ],
    )

    sidecar = ROOT / "submission/checks.json"
    checks = json.loads(sidecar.read_bytes())
    checks["bundles"] = {
        p.name: dict(bytes=p.stat().st_size, sha256=sha256(p.read_bytes()).hexdigest())
        for p in (
            ROOT / "submission/lekhaguard-source.zip",
            ROOT / "submission/lekhaguard-evidence.zip",
        )
    }
    sidecar.write_text(
        json.dumps(checks, indent=2) + "\n", encoding="utf8", newline="\n"
    )
