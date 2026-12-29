import json
import random
from hashlib import sha256

import pytest

from spendops.evaluate import gold_set
from spendops.generator import ExpenseSimulation, generate


def test_original_experiment_inputs():
    # Canonical JSON hashes of both ordered lists from the original study,
    # including every field and label. An unchanged aggregate is insufficient.
    def digest(sample):
        encoded = json.dumps(sample, sort_keys=True, separators=(",", ":")).encode()
        return sha256(encoded).hexdigest()

    state = random.getstate()
    assert digest(generate()) == "9b09fcc4b271313c221ba8d69a05c0340bb6b028b3cf6c13d5e0ddbac7f53dd5"
    assert digest(gold_set()) == "f434f9393cb04803d7db6ecffca4e2a3ab6cda11daaa331826932488c8f85b9c"
    assert random.getstate() == state


@pytest.mark.parametrize("seed", [None, True, "42", 42.5])
def test_seed_must_be_an_integer(seed):
    with pytest.raises(TypeError, match="integer simulation seed"):
        generate(1, seed)
    with pytest.raises(TypeError, match="integer simulation seed"):
        gold_set(1, seed)


def test_stream_cannot_silently_switch_to_system_entropy():
    with pytest.raises(TypeError):
        ExpenseSimulation()
    sim = ExpenseSimulation(7)
    original = sim.amount(20)
    with pytest.raises(TypeError, match="integer simulation seed"):
        sim.seed()
    sim.seed(7)
    assert sim.amount(20) == original


def test_check_all_labels_before_sampling_without_consuming_draws():
    records, labels = generate(4)
    sim = ExpenseSimulation(123)
    before = sim.getstate()
    with pytest.raises(ValueError, match="out of order"):
        sim.sample_labeled(records, labels[::-1], 1)
    with pytest.raises(ValueError):
        sim.sample_labeled(records, labels[:-1], 1)
    assert sim.getstate() == before
    draws, truth = sim.sample_labeled(records, labels, 3)
    assert len({r["record_id"] for r in draws}) == 3
    assert [r["record_id"] for r in draws] == [r["record_id"] for r in truth]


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
