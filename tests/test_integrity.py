import zipfile

import pytest
from import_kaggle_results import inspect_zip
from lekhaguard.experiment import DEFAULT, dispatch, fingerprint


@pytest.mark.parametrize(
    "path",
    [
        "../bad.json",
        "sub/../../bad.json",
        "C:/oops.json",
        "z\\bad.json",
        "file.exe",
        "passwd.env",
    ],
)
def test_archive_rejects(tmp_path, path):
    with zipfile.ZipFile(tmp_path / "bad.zip", "w") as z:
        z.writestr(path, b"{}")
        with pytest.raises(ValueError):
            inspect_zip(z)


def test_empty_export(tmp_path):
    c = {
        **DEFAULT,
        "output_dir": str(tmp_path),
        "execution": {
            "stage": "export",
            "run_locked_test": False,
            "invocation_id": "attempt1",
        },
    }
    c["experiment_fingerprint"] = fingerprint(c)
    assert dispatch(c, "export") == "partial"
    with zipfile.ZipFile(tmp_path / "exports/lekhaguard_evidence.zip") as z:
        inspect_zip(z)
        assert "predictions.jsonl" in z.namelist()
        assert not z.read("predictions.jsonl")
        assert all(not f.endswith((".env", ".bin")) for f in z.namelist())
