from spendops.pipeline import process_batch


def rec(**over):
    base = {
        "record_id": "T-1",
        "record_type": "card_transaction",
        "vendor": "Staples",
        "description": "paper toner supplies",
        "amount": 60.0,
        "currency": "USD",
        "category_recorded": "Office Supplies",
        "submitted_at": "2026-11-01T10:00:00+00:00",
        "department": "Operations",
        "submitter": "EMP-001",
        "receipt_attached": True,
        "approval_step": "manager",
        "status": "pending",
        "days_in_approval": 1.0,
        "invoice_number": None,
    }
    base.update(over)
    return base


def test_clean_record_auto_approve_eligible():
    [r] = process_batch([rec()])
    assert r["decision"] == "auto_approve_eligible"
    assert r["category_predicted"] == "Office Supplies"
    assert r["flags"] == []


def test_over_limit_flagged_never_auto_approved():
    [r] = process_batch([rec(amount=2500.0)])
    assert r["has_policy_violation"]
    assert "over_limit" in r["flag_types"]
    assert r["decision"] == "approval_queue"


def test_missing_receipt_flagged():
    [r] = process_batch([rec(amount=200.0, receipt_attached=False)])
    assert "missing_receipt" in r["flag_types"]
    assert r["decision"] == "approval_queue"


def test_receipt_not_required_for_small_amounts():
    [r] = process_batch([rec(amount=50.0, receipt_attached=False)])
    assert "missing_receipt" not in r["flag_types"]


def test_duplicate_invoice_flagged():
    inv = rec(record_type="invoice", invoice_number="INV-9", amount=300.0)
    results = process_batch([inv, dict(inv, record_id="T-2")])
    assert "duplicate" not in results[0]["flag_types"]
    assert "duplicate" in results[1]["flag_types"]
    assert results[1]["decision"] == "approval_queue"


def test_no_flagged_record_is_ever_auto_approved():
    batch = [
        rec(record_id=f"T-{i}", amount=a, receipt_attached=rc)
        for i, (a, rc) in enumerate([(2500.0, True), (200.0, False), (60.0, True), (9000.0, False)])
    ]
    for r in process_batch(batch):
        if r["flags"]:
            assert r["decision"] == "approval_queue"
