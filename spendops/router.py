"""Model router: cheap/fast tier for easy cases, strong tier for hard ones.

Routing signals are all observable *before* classification (that is the
whole point — you cannot use the answer to decide how hard the question is):

- vendor is not a canonical vendor for any category (unknown / ambiguous)
- description is generic or very short (no keyword signal)
- amount is large (>$5,000: mistakes are expensive)
- record is a procurement request (commitment, not yet a transaction)

Every routing decision is logged with tier, modelled cost, measured latency
and the backend's confidence, so the cost/quality trade-off is auditable
per task instead of asserted in aggregate.
"""

from __future__ import annotations

import time

from .backends import DeepRulesBackend, FastRulesBackend
from .catalog import GENERIC_DESCRIPTIONS, VENDOR_TO_CATEGORY

LARGE_AMOUNT = 5000.0


def difficulty_signals(record: dict) -> list[str]:
    signals = []
    if record["vendor"] not in VENDOR_TO_CATEGORY:
        signals.append("unknown_or_ambiguous_vendor")
    desc = (record.get("description") or "").strip().lower()
    if desc in GENERIC_DESCRIPTIONS or len(desc.split()) < 3:
        signals.append("generic_description")
    if record["amount"] > LARGE_AMOUNT:
        signals.append("large_amount")
    if record.get("record_type") == "procurement_request":
        signals.append("procurement_commitment")
    return signals


class ModelRouter:
    def __init__(self, cheap=None, strong=None):
        self.cheap = cheap or FastRulesBackend()
        self.strong = strong or DeepRulesBackend()

    def classify(self, record: dict) -> dict:
        signals = difficulty_signals(record)
        backend = self.strong if signals else self.cheap
        start = time.perf_counter()
        category, confidence = backend.classify(record)
        latency_ms = (time.perf_counter() - start) * 1000.0
        return {
            "category": category,
            "confidence": confidence,
            "tier": "strong" if backend is self.strong else "cheap",
            "backend": backend.name,
            "cost_usd": backend.cost_per_task_usd,
            "latency_ms": round(latency_ms, 3),
            "difficulty_signals": signals,
        }
