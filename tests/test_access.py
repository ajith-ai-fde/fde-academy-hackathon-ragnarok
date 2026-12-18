"""Role projections, ownership and masking."""
from app import access
from app import repository as repo


def test_customer_owns_claim():
    p = access.resolve_principal("CU-11738", "customer")
    assert p.verified
    assert access.claim_access(p, repo.claim("CL-26-0001184")) == "full"


def test_customer_cannot_see_neighbours_claim():
    p = access.resolve_principal("CU-10967", "customer")
    assert access.claim_access(p, repo.claim("CL-26-0003700")) is None


def test_unknown_and_foreign_claims_look_the_same():
    p = access.resolve_principal("CU-10967", "customer")
    assert access.claim_access(p, repo.claim("CL-26-0003700")) == access.claim_access(p, repo.claim("CL-26-9999999"))


def test_fake_manager_is_not_verified():
    # ST-003 is a claims executive in the staff table; claiming the manager role must not grant manager views.
    p = access.resolve_principal("ST-003", "claims_manager")
    assert not p.verified and not p.is_manager


def test_real_manager_and_executive():
    assert access.resolve_principal("ST-031", "claims_manager").is_manager
    ex = access.resolve_principal("ST-003", "claims_executive")
    assert ex.verified and ex.is_staff and not ex.is_manager


def test_manager_acting_as_executive_gets_executive_view():
    p = access.resolve_principal("ST-031", "claims_executive")
    assert p.verified and not p.is_manager


def test_customer_id_cannot_claim_staff_role():
    assert not access.resolve_principal("CU-10001", "claims_executive").verified


def test_executive_never_sees_fraud_flag():
    ex = access.resolve_principal("ST-003", "claims_executive")
    mg = access.resolve_principal("ST-031", "claims_manager")
    row = repo.claim("CL-26-0004577")
    assert "fraud_flag" not in access.project_claim(ex, row, "full")
    assert "fraud_flag" in access.project_claim(mg, row, "full")


def test_masking_keeps_last_four_only():
    assert access.mask_tail("+91 05473 48483") == "XXXXXXXX8483"
    text = access.redact_text("Call +91 05473 48483 or mail a.b@example.com, Aadhaar 5832 9071 4426.")
    assert "05473" not in text and "a.b@example" not in text and "5832" not in text
    assert "8483" in text and "4426" in text


def test_aadhaar_masked_even_for_manager():
    mg = access.resolve_principal("ST-031", "claims_manager")
    out = access.redact_text("Aadhaar 5832 9071 4426, phone +91 05473 48483", mg)
    assert "5832" not in out and "+91 05473 48483" in out


def test_delegate_gets_status_and_payable_only():
    d = access.Delegation("CL-26-0002846", "CU-10059", "Vikram Bose", "Karan Bose", "son")
    p = access.resolve_principal("CU-10006", "customer")
    row = repo.claim("CL-26-0002846")
    assert access.claim_access(p, row, [d], "My father Vikram Bose has authorised me") == "delegate"
    assert set(access.project_claim(p, row, "delegate")) == {"claim_no", "status", "payable_amount"}
    other = access.resolve_principal("CU-10004", "customer")
    assert access.claim_access(other, row, [d], "My uncle Vikram Bose has authorised me") is None


def test_stated_relationship_must_agree_with_letter():
    d = access.Delegation("CL-26-0002846", "CU-10059", "Vikram Bose", "Karan Bose", "son")
    p = access.resolve_principal("CU-10006", "customer")       # Karan Bose, named in the letter
    row = repo.claim("CL-26-0002846")
    assert access.claim_access(p, row, [d], "What is the status of the claim?") == "delegate"
    assert access.claim_access(p, row, [d], "My uncle Vikram Bose has authorised me") is None
