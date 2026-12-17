"""Pluggable classification backends.

Two deterministic local backends ship in the box so the whole system runs
with **no API keys** — in CI, on a visitor's laptop, anywhere:

- ``FastRulesBackend``  — the cheap/fast tier: canonical vendor lookup plus a
  single keyword pass.
- ``DeepRulesBackend``  — the strong tier: vendor aliases, weighted keyword
  scoring, department priors and per-category amount-range priors.

``LLMBackend`` documents the interface an LLM-backed classifier must satisfy
to be dropped into the router in place of either tier. It is intentionally
not wired to any provider: this project ships keyless by design.

Costs are *modelled* per-task prices (documented in the README), used to
compare routing strategies; latency is measured for real with a clock.
"""
from __future__ import annotations

import re

from .catalog import CATEGORIES, VENDOR_TO_CATEGORY

_TOKEN = re.compile(r"[a-z]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall((text or "").lower())


class FastRulesBackend:
    name = "fast-rules-v1"
    cost_per_task_usd = 0.0002  # modelled: a cheap/small model or pure rules

    def classify(self, record: dict) -> tuple[str, float]:
        vendor_hit = VENDOR_TO_CATEGORY.get(record["vendor"])
        tokens = set(_tokens(record.get("description", "")))
        best, best_score = None, 0
        for category, spec in CATEGORIES.items():
            score = sum(1 for kw in spec["keywords"] if kw in tokens)
            if score > best_score:
                best, best_score = category, score
        if vendor_hit:
            return vendor_hit, 0.95 if best == vendor_hit else 0.75
        if best is not None:
            return best, 0.55
        return "Office Supplies", 0.20  # documented fallback


# Department -> likely categories, used only by the strong tier.
DEPT_PRIORS = {
    "Marketing": ["Marketing", "Software & SaaS"],
    "Engineering": ["Software & SaaS", "Cloud & Hosting", "Hardware & IT Equipment"],
    "Sales": ["Travel - Airfare", "Travel - Lodging", "Meals & Catering"],
    "Finance": ["Professional Services", "Software & SaaS"],
    "Operations": ["Shipping & Logistics", "Office Supplies"],
    "Customer Success": ["Travel - Airfare", "Meals & Catering", "Software & SaaS"],
    "People": ["Meals & Catering", "Office Supplies", "Professional Services"],
    "Product": ["Software & SaaS", "Hardware & IT Equipment"],
}


class DeepRulesBackend:
    name = "deep-rules-v1"
    cost_per_task_usd = 0.0020  # modelled: a large/frontier model call

    def classify(self, record: dict) -> tuple[str, float]:
        tokens = _tokens(record.get("description", ""))
        token_set = set(tokens)
        vendor_hit = VENDOR_TO_CATEGORY.get(record["vendor"])
        amount = record["amount"]
        scores: dict[str, float] = {}
        for category, spec in CATEGORIES.items():
            score = 0.0
            for kw in spec["keywords"]:
                if kw in token_set:
                    score += 2.0
            if vendor_hit == category:
                score += 5.0
            # amount plausibility: log-distance from the category median
            import math
            if amount > 0:
                dist = abs(math.log(amount / spec["median_amount"]))
                score += max(0.0, 3.0 - 1.6 * dist)
            if category in DEPT_PRIORS.get(record.get("department", ""), []):
                score += 1.25
            scores[category] = score
        best = max(scores, key=scores.get)
        total = sum(max(0.0, s) for s in scores.values()) or 1.0
        confidence = round(max(0.05, min(0.99, scores[best] / total + 0.35)), 3)
        return best, confidence


class LLMBackend:
    """Interface stub for an LLM-backed classifier (not shipped wired-up).

    To use one: implement ``classify(record) -> (category, confidence)`` and
    set ``name`` / ``cost_per_task_usd``, then pass the instance to
    ``ModelRouter(cheap=..., strong=...)``. Keeping this boundary clean is
    the point of the router: tiers are interchangeable.
    """

    name = "llm-unconfigured"
    cost_per_task_usd = 0.0

    def classify(self, record: dict) -> tuple[str, float]:
        raise NotImplementedError(
            "No LLM backend is configured. The shipped local backends need "
            "no API keys; see README 'Plugging in an LLM backend'."
        )
