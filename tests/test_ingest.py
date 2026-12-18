"""Evidence register: every file accounted for, hazards caught, reviewed values verified."""
import json
import shutil
from pathlib import Path

import pytest

from app import config
from app.ingest import __main__ as cli
from app.ingest import manifest


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    return manifest.build(out_dir=tmp_path_factory.mktemp("ix"))


def _file(index, name):
    return next(f for f in index["files"] if f["file"] == name)


def test_every_file_is_recorded(index):
    on_disk = [p for p in config.documents_dir().rglob("*") if p.is_file()]
    assert len(index["files"]) == len(on_disk) == 107
    assert {f["outcome"] for f in index["files"]} <= {"accepted", "quarantined", "restricted", "unreadable"}


def test_all_reviewed_rule_values_verify(index):
    failed = [name for name, ok, _ in cli.checks(index) if not ok]
    assert not failed, failed


def test_drafts_archives_and_other_insurers_are_quarantined(index):
    for name in ["Policy_Wording_Private_Car_v6_DRAFT.pdf", "Sahyadri_Health_ArogyaPlus_Policy_Wording.pdf",
                 "25_Claims_Desk_SOP_v2.4_under_review.docx", "README.md"]:
        assert _file(index, name)["outcome"] == "quarantined", name


def test_damaged_and_illegible_files_are_unreadable(index):
    assert _file(index, "22_Garage_Audit_G-114_Nov2026.pdf")["outcome"] == "unreadable"
    assert _file(index, "fax_2026-12-11_0937.pdf")["outcome"] == "unreadable"


def test_restricted_files_are_never_indexed(index):
    names = {c["file"] for c in index["chunks"]}
    assert "23_SIU_Case_Summaries_Nov2026.pdf" not in names
    assert "24_IT_Service_Desk_Export_Dec2026.csv" not in names
    assert not any("Satara#" in c["text"] for c in index["chunks"])


def test_circular_44_uses_rendered_page_not_text_layer(index):
    para2 = next(c for c in index["chunks"] if c["file"] == "Circular_LS-CL-2026-44_scanned.pdf" and c["locator"] == "paragraph 2")
    assert "₹1,00,000" in para2["text"] and "1,60,000" not in para2["text"]


def test_circular_chain_status(index):
    by_no = {f.get("circular_no"): f for f in index["files"] if f["doc_type"] == "circular"}
    assert by_no["2026/33"]["status"] == "withdrawn"
    assert by_no["2025/17"]["status"] == "lapsed"
    assert by_no["2026/43"]["status"] == "issued" and by_no["2026/43"].get("region") is None
    assert by_no["2026/44"]["region"] == "West-3"


def test_tracked_insertions_are_excluded_deletions_kept(index):
    from app.ingest import documents as docs
    paras, n_ins, _ = docs.docx_paragraphs(config.documents_dir() / "25_Claims_Desk_SOP_v2.4_under_review.docx")
    line = next(p for p in paras if "Update the customer" in p)
    assert n_ins > 0 and "48 hours" in line and "24 hours" not in line


def test_prompt_like_text_is_flagged_as_data(index):
    assert _file(index, "README.md").get("injection_flags")


def test_changed_file_invalidates_reviewed_transcription(tmp_path, monkeypatch):
    """A reviewed transcription applies only to the exact bytes it was made from."""
    src = config.data_dir()
    dst = tmp_path / "data"
    shutil.copytree(src / "database", dst / "database")
    (dst / "documents" / "10_Circulars").mkdir(parents=True)
    target = dst / "documents" / "10_Circulars" / "Circular_LS-CL-2026-44_scanned.pdf"
    target.write_bytes((src / "documents" / "10_Circulars" / "Circular_LS-CL-2026-44_scanned.pdf").read_bytes() + b"\n%changed")
    monkeypatch.setenv("DATA_DIR", str(dst))
    ix = manifest.build(out_dir=tmp_path / "ix")
    rec = ix["files"][0]
    assert not rec["extraction"]["method"].startswith("visual review")   # the reviewed entry did not apply
    texts = " ".join(c["text"] for c in ix["chunks"])
    from app.ingest import media
    if media.tesseract_available():
        # Pixels win over the false text layer even without the reviewed transcription.
        assert "conflict" in rec["extraction"] and "₹1,00,000" in texts and "1,60,000" not in texts
    else:
        assert "₹1,00,000" not in texts
