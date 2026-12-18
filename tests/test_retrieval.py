"""Retrieval behaviour: eligibility, status filters, version preference and link following."""
from app import retrieval


def _cites(hits):
    return [h.citation for h in hits]


def test_restricted_and_quarantined_never_returned():
    for q in ["SIU recommendation password", "wording version 6 draft 72 hours", "hospitalisation 48 hours insurer"]:
        for h in retrieval.search(q, role="claims_manager", k=10):
            assert h.chunk["outcome"] == "accepted", h.citation
            assert "Sahyadri" not in h.chunk["file"] and "DRAFT" not in h.chunk["file"]


def test_proposed_endorsement_not_final_evidence():
    hits = retrieval.search("towing limit inside Mumbai metro city", k=10, links=False)
    assert not any("E-09" in h.citation for h in hits)


def test_version_in_question_prefers_that_wording():
    top = retrieval.search("Under version 3 which costs count toward the constructive loss threshold?", k=1, links=False)[0]
    assert top.chunk["file"] == "02_Policy_Wording_Private_Car_v3.pdf" and top.chunk["locator"] == "clause C7"


def test_link_following_reaches_endorsement_and_definition():
    hits = retrieval.search("towing allowance after a collision in Nashik", k=5)
    cites = _cites(hits)
    assert any(c.endswith("section 7.3") for c in cites)
    assert any("endorsement E-07" in c for c in cites)


def test_customer_cannot_retrieve_staff_records():
    hits = retrieval.search("chat message time of loss CL-26-0001886", role="customer", k=10)
    assert not any(h.chunk["doc_type"] in ("chat", "letter", "field_note", "email") for h in hits)


def test_hinglish_expansion_finds_nil_dep_tyres():
    hits = retrieval.search("Mere claim mein tyre pe depreciation kitna katega agar Nil Dep hai?", role="customer", k=5)
    assert any(h.citation.endswith("clause N2") for h in hits)


def test_rc_synonym_finds_digilocker_rule():
    hits = retrieval.search("I have lost my RC book. What can I give instead?", role="customer", k=5)
    assert any(h.citation == "16_Motor_Claims_Manual_2026.pdf, section 3.4" for h in hits)
