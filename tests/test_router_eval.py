import json
from pathlib import Path

from spendops.evaluate import gold_set, run_eval
from spendops.generator import generate
from spendops.pipeline import process_batch
from spendops.router import ModelRouter, difficulty_signals


def easy_record():
    return {
        "record_id": "E-1",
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


def test_easy_case_uses_cheap_tier():
    out = ModelRouter().classify(easy_record())
    assert out["tier"] == "cheap"
    assert out["difficulty_signals"] == []


def test_ambiguous_vendor_escalates_to_strong_tier():
    r = easy_record()
    r["vendor"] = "Global Services LLC"
    r["description"] = "services rendered"
    assert "unknown_or_ambiguous_vendor" in difficulty_signals(r)
    assert ModelRouter().classify(r)["tier"] == "strong"


def test_large_amount_escalates():
    r = easy_record()
    r["amount"] = 9000.0
    assert ModelRouter().classify(r)["tier"] == "strong"


def test_router_logs_cost_and_latency():
    out = ModelRouter().classify(easy_record())
    assert out["cost_usd"] > 0
    assert out["latency_ms"] >= 0
    assert out["backend"]


def test_gold_set_is_deterministic():
    r1, t1 = gold_set(50)
    r2, t2 = gold_set(50)
    assert [x["record_id"] for x in r1] == [x["record_id"] for x in r2]
    assert t1 == t2


def test_eval_reproducible_and_router_beats_baseline_accuracy():
    first = run_eval()
    second = run_eval()
    for key in ("categorization_accuracy", "policy_f1", "avg_cost_per_task_usd"):
        assert first["router"][key] == second["router"][key]
    assert (
        first["router"]["categorization_accuracy"]
        >= first["single_tier_baseline"]["categorization_accuracy"]
    )


def test_reproduces_the_published_rules_report_except_measured_timing():
    saved = Path(__file__).resolve().parents[1] / "eval" / "results.json"
    expected = json.loads(saved.read_text(encoding="utf-8"))
    actual = run_eval()
    for strategy in ("router", "single_tier_baseline"):
        assert actual[strategy].pop("avg_latency_ms") >= 0
        expected[strategy].pop("avg_latency_ms")
    assert actual == expected


def test_pipeline_on_generated_batch_shape():
    records, _truth = generate(100, seed=42)
    results = process_batch(records)
    assert len(results) == 100
    assert all(r["decision"] in ("approval_queue", "auto_approve_eligible") for r in results)
