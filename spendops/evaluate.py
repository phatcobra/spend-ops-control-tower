"""Eval harness: router vs single-tier baseline on a gold-labeled set.

The gold set is 200 cases drawn deterministically from the generator's
ground truth (the labels a human ops team would have produced by hand).
Both strategies run the *same* policy engine; they differ only in how
classification is routed, so the comparison isolates the router's effect.

Reports, per strategy: categorization accuracy, policy-flag precision /
recall / F1, modelled cost per task, measured mean latency, and (router
only) the tier split. Written to eval/results.json.

Run:  python -m spendops.evaluate
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from .backends import FastRulesBackend
from .generator import generate
from .pipeline import process_batch
from .router import ModelRouter

GOLD_SEED = 123
GOLD_SIZE = 200


def gold_set(size: int = GOLD_SIZE, seed: int = GOLD_SEED):
    """Recreate the published sample indices. This is a reproducible simulation."""
    records, truth = generate(10000, seed=42)
    rng = random.Random(seed)
    idx = rng.sample(range(len(records)), size)
    return [records[i] for i in idx], [truth[i] for i in idx]


class _SingleTierRouter(ModelRouter):
    """Baseline: every task goes to the cheap tier, no routing."""

    def classify(self, record):
        import time

        start = time.perf_counter()
        category, confidence = self.cheap.classify(record)
        return {
            "category": category,
            "confidence": confidence,
            "tier": "cheap",
            "backend": self.cheap.name,
            "cost_usd": self.cheap.cost_per_task_usd,
            "latency_ms": round((time.perf_counter() - start) * 1000.0, 3),
            "difficulty_signals": [],
        }


def _policy_scores(results: list[dict], labels: dict[str, dict]) -> dict[str, float]:
    decisions = Counter(
        (record["has_policy_violation"], labels[record["record_id"]]["is_policy_violation"])
        for record in results
    )
    tp, fp, fn = decisions[True, True], decisions[True, False], decisions[False, True]
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "policy_precision": round(precision, 4),
        "policy_recall": round(recall, 4),
        "policy_f1": round(f1, 4),
    }


def _score(results: list[dict], truth: list[dict]) -> dict:
    t = {x["record_id"]: x for x in truth}
    n = len(results)
    cat_correct = sum(
        1 for r in results if r["category_predicted"] == t[r["record_id"]]["category_true"]
    )
    tiers = Counter(r["tier"] for r in results)
    total_cost = sum(r["cost_usd"] for r in results)
    return {
        "cases": n,
        "categorization_accuracy": round(cat_correct / n, 4),
        **_policy_scores(results, t),
        "avg_cost_per_task_usd": round(total_cost / n, 6),
        "total_cost_usd": round(total_cost, 4),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / n, 3),
        "tier_split": dict(tiers),
        "flagged_to_approval_queue": sum(1 for r in results if r["decision"] == "approval_queue"),
    }


def run_eval() -> dict:
    records, truth = gold_set()
    router_results = process_batch(records, ModelRouter())
    baseline_results = process_batch(records, _SingleTierRouter(cheap=FastRulesBackend()))
    return {
        "gold_set": {
            "size": len(records),
            "seed": GOLD_SEED,
            "source": "generator ground truth (seed=42 dataset)",
        },
        "router": _score(router_results, truth),
        "single_tier_baseline": _score(baseline_results, truth),
        "notes": [
            "Costs are modelled per-task prices for each tier (see backends.py); "
            "latency is measured locally and will vary by machine.",
            "Policy precision/recall is about flagging true policy violations "
            "(over-limit, missing receipt, duplicate) for human review.",
        ],
    }


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    results = run_eval()
    out = root / "eval"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    r, b = results["router"], results["single_tier_baseline"]
    print(
        f"router:   acc={r['categorization_accuracy']:.2%} f1={r['policy_f1']:.3f} "
        f"cost/task=${r['avg_cost_per_task_usd']:.4f} latency={r['avg_latency_ms']}ms"
    )
    print(
        f"baseline: acc={b['categorization_accuracy']:.2%} f1={b['policy_f1']:.3f} "
        f"cost/task=${b['avg_cost_per_task_usd']:.4f} latency={b['avg_latency_ms']}ms"
    )


if __name__ == "__main__":
    main()
