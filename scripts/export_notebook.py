"""Materialize a notebook from the committed template, leaving tracked source unchanged."""

import argparse
import json
import re
import subprocess
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]


def build(ref, output):
    if not re.fullmatch("[a-f0-9]{40}", ref):
        raise ValueError("Full implementation SHA required")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    if git("rev-parse", ref + "^{commit}").decode().strip() != ref:
        raise ValueError("Unknown commit")
    template = json.loads(git("show", ref + ":notebooks/patram_kaggle.ipynb"))
    cell = template["cells"][2]
    src = "".join(cell["source"])
    if src.count("REPO_REF = 'IMPLEMENTATION_SHA'") != 1:
        raise ValueError("Wrong template")
    cell["source"] = src.replace("'IMPLEMENTATION_SHA'", repr(ref)).splitlines(True)
    template["metadata"]["lekhaguard"]["adapter_commit"] = ref
    data = json.dumps(template, ensure_ascii=False, indent=1) + "\n"
    nbformat.validate(nbformat.reads(data, as_version=4))
    for cell in template["cells"]:
        if cell["cell_type"] == "code":
            assert not cell["outputs"] and cell["execution_count"] is None
            compile("".join(cell["source"]), "kaggle", "exec")
    output = output.resolve()
    if output.is_relative_to(ROOT) and not output.is_relative_to(ROOT / ".local"):
        raise ValueError("Export into Downloads or .local only")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(data, encoding="utf8", newline="\n")
    print(output, ref)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--ref", required=True)
    cli.add_argument(
        "--output",
        type=Path,
        default=Path.home() / "Downloads/LekhaGuard-Patram-Kaggle.ipynb",
    )
    a = cli.parse_args()
    build(a.ref, a.output)
