"""A pre-test replay is valuable evidence and cannot satisfy the full importer."""

from zipfile import ZipFile

import pytest
from import_kaggle_results import PILOT_REF, verify, verify_pilot
from lekhaguard.experiment import ROOT, load
from pilot import replay


def test_pilot_reproduces_statistics():
    stats = replay()
    invoices = next(
        r
        for r in stats["slices"]
        if (r["slice"], r["split"], r["domain"], r["arm"])
        == ("all", "development", "invoice", "B0")
    )
    assert (invoices["extracted"], invoices["supported"], invoices["false_accept"]) == (
        898,
        900,
        55,
    )
    assert not any(r["attempted"] for r in stats["slices"] if r["split"] == "test")
    assert (
        load(ROOT / "evidence/pilot.json")["policy_lock"]["thresholds"]["invoice"]["B4"]
        == -1
    )


def test_unknown_archive_is_not_a_pilot(tmp_path):
    path = tmp_path / "pretend.zip"
    with ZipFile(path, "w") as z:
        z.writestr("experiment.json", "{}")
    with pytest.raises(ValueError, match="Only the reviewed"):
        verify_pilot(path)
    with pytest.raises(ValueError, match="cannot be published"):
        verify(path, PILOT_REF, "nf4_fp16")
