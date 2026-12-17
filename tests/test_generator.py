import json

from spendops.generator import generate


def test_determinism():
    r1, t1 = generate(500, seed=42)
    r2, t2 = generate(500, seed=42)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    assert json.dumps(t1, sort_keys=True) == json.dumps(t2, sort_keys=True)


def test_different_seed_differs():
    r1, _ = generate(200, seed=42)
    r2, _ = generate(200, seed=7)
    assert r1 != r2


def test_records_do_not_leak_truth():
    records, truth = generate(200, seed=42)
    for r in records:
        assert "category_true" not in r
        assert "is_policy_violation" not in r
    assert len(records) == len(truth) == 200


def test_friction_is_planted():
    _records, truth = generate(10000, seed=42)
    assert any(t["is_miscategorized"] for t in truth)
    assert any(t["is_duplicate"] for t in truth)
    assert any(t["is_stuck"] for t in truth)
    assert any(t["is_policy_violation"] for t in truth)
    assert any(t["difficulty"] == "hard" for t in truth)
