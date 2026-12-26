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
                    "PROJECT_STATUS.md",
                    "submission/demo_script.md",
                    "submission/feedback.md",
                    "submission/checks.json",
                )
            )
        ],
    )
