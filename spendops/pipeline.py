"""Intake pipeline: categorize -> policy check -> risk flag -> decision.

Human-in-the-loop rule, enforced here and covered by tests: a record with
ANY policy flag goes to the approval queue. Flagged records are never
auto-approved, no matter how confident the classifier is.
"""

from __future__ import annotations

from .policy import check_policy
from .router import ModelRouter

POLICY_FLAG_TYPES = {"over_limit", "missing_receipt", "duplicate"}


def process_batch(records: list[dict], router: ModelRouter | None = None) -> list[dict]:
    router = router or ModelRouter()
    seen_keys: set = set()
    results = []
    for record in records:
        routed = router.classify(record)
        flags = check_policy(record, routed["category"], seen_keys)
        flag_types = [f["type"] for f in flags]
        policy_flags = [t for t in flag_types if t in POLICY_FLAG_TYPES]
        if policy_flags:
            decision = "approval_queue"
            risk = (
                "high" if "duplicate" in policy_flags or "over_limit" in policy_flags else "medium"
            )
        elif flags:  # e.g. category mismatch only: recode, then it can proceed
            decision = "approval_queue"
            risk = "low"
        else:
            decision = "auto_approve_eligible"
            risk = "low"
        results.append(
            {
                "record_id": record["record_id"],
                "category_predicted": routed["category"],
                "confidence": routed["confidence"],
                "tier": routed["tier"],
                "backend": routed["backend"],
                "cost_usd": routed["cost_usd"],
                "latency_ms": routed["latency_ms"],
                "difficulty_signals": routed["difficulty_signals"],
                "flags": flags,
                "flag_types": flag_types,
                "has_policy_violation": bool(policy_flags),
                "risk_level": risk,
                "decision": decision,
            }
        )
    return results
