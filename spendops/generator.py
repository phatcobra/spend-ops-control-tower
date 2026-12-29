"""Deterministic synthetic spend-data generator.

Produces card transactions, invoices and procurement requests with a
planted, ground-truth-labelled set of operational friction:

- miscategorized spend (recorded category != true category)
- over-policy-limit amounts
- missing receipts on amounts that require one
- duplicate invoices (same vendor / amount / invoice number submitted twice)
- stuck approvals (pending far beyond the normal cycle)

The public records deliberately do NOT contain the true category or the
friction labels. Ground truth is returned (and written) separately, exactly
like a real gold set an operations team would label by hand.

Run:  python -m spendops.generator --count 10000 --out data/
"""

from __future__ import annotations

import argparse
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .catalog import (
    AMBIGUOUS_VENDORS,
    APPROVAL_STEPS,
    CATEGORIES,
    DEPARTMENTS,
    GENERIC_DESCRIPTIONS,
    RECEIPT_REQUIRED_ABOVE,
)

RECORD_TYPES = ["card_transaction"] * 60 + ["invoice"] * 25 + ["procurement_request"] * 15
BASE_TIME = datetime(2026, 9, 1, tzinfo=UTC)


class ExpenseSimulation(random.Random):
    """Predictable draws for the synthetic expense study only.

    Every stream must start from a recorded integer. Never use these draws
    for credentials, security decisions or real payment identifiers.
    """

    def __init__(self, seed: int) -> None:
        super().__init__(seed)

    def seed(self, a: object = None, version: int = 2) -> None:
        # Random normally accepts None and seeds from the OS or current time.
        if type(a) is not int:
            raise TypeError("An explicit integer simulation seed is required")
        super().seed(a, version)

    def amount(self, median: float) -> float:
        """Draw the original study's lognormal dollar amount with a $5 floor."""
        return round(max(5.0, self.lognormvariate(math.log(median), 0.65)), 2)

    def sample_labeled(
        self, records: list[dict], labels: list[dict], size: int
    ) -> tuple[list[dict], list[dict]]:
        """Sample without replacement, rejecting mismatched labels before drawing."""
        for record, label in zip(records, labels, strict=True):
            if record["record_id"] != label["record_id"]:
                raise ValueError("Expense records and labels are out of order")
        indices = self.sample(range(len(records)), size)
        return [records[i] for i in indices], [labels[i] for i in indices]


def generate(count: int = 10000, seed: int = 42):
    """Use a fixed simulation seed to reproduce synthetic records and labels.

    These public fixture IDs and amounts require repeatability, never secrecy.
    """
    rng = ExpenseSimulation(seed)
    categories = list(CATEGORIES)
    records, truth = [], []
    invoice_pool: list[tuple[str, float, str]] = []  # vendor, amount, invoice number

    for i in range(count):
        record_type = rng.choice(RECORD_TYPES)
        category = rng.choice(categories)
        spec = CATEGORIES[category]
        rid = f"REC-{i + 1:05d}"
        submitted = BASE_TIME + timedelta(days=rng.uniform(0, 90), hours=rng.uniform(0, 12))
        amount = rng.amount(spec["median_amount"])
        department = rng.choice(DEPARTMENTS)
        submitter = f"EMP-{rng.randint(1, 240):03d}"

        # --- hard case: ambiguous vendor + generic description -------------
        hard = rng.random() < 0.12
        if hard:
            vendor = rng.choice(AMBIGUOUS_VENDORS)
            description = rng.choice(GENERIC_DESCRIPTIONS)
        else:
            vendor = rng.choice(spec["vendors"])
            kw = rng.sample(spec["keywords"], k=min(2, len(spec["keywords"])))
            description = f"{' '.join(kw)} — {vendor} ({department.lower()})"

        violation_types = []

        # --- planted: over policy limit ------------------------------------
        if rng.random() < 0.05:
            amount = round(spec["limit"] * rng.uniform(1.05, 1.9), 2)
            violation_types.append("over_limit")

        # --- planted: missing receipt where one is required ----------------
        receipt_attached = True
        if amount > RECEIPT_REQUIRED_ABOVE and rng.random() < 0.07:
            receipt_attached = False
            violation_types.append("missing_receipt")
        elif amount <= RECEIPT_REQUIRED_ABOVE:
            receipt_attached = rng.random() < 0.7

        # --- planted: miscategorized ---------------------------------------
        recorded = category
        miscategorized = rng.random() < 0.08
        if miscategorized:
            recorded = rng.choice([c for c in categories if c != category])

        # --- approval state / planted: stuck -------------------------------
        stuck = rng.random() < 0.10
        if stuck:
            days_in_approval = round(rng.uniform(6, 21), 1)
            status = "pending"
        else:
            days_in_approval = round(rng.uniform(0.2, 4.0), 1)
            status = rng.choice(["approved", "approved", "approved", "pending"])

        invoice_number = None
        is_duplicate = False
        if record_type == "invoice":
            invoice_number = f"INV-{rng.randint(10000, 98999)}"
            # --- planted: duplicate invoice --------------------------------
            if invoice_pool and rng.random() < 0.06:
                vendor, amount, invoice_number = rng.choice(invoice_pool)
                is_duplicate = True
                violation_types.append("duplicate")
            else:
                invoice_pool.append((vendor, amount, invoice_number))

        record = {
            "record_id": rid,
            "record_type": record_type,
            "vendor": vendor,
            "description": description,
            "amount": amount,
            "currency": "USD",
            "category_recorded": recorded,
            "submitted_at": submitted.isoformat(),
            "department": department,
            "submitter": submitter,
            "receipt_attached": receipt_attached,
            "approval_step": rng.choice(APPROVAL_STEPS),
            "status": status,
            "days_in_approval": days_in_approval,
            "invoice_number": invoice_number,
        }
        label = {
            "record_id": rid,
            "category_true": category,
            "is_policy_violation": bool(violation_types),
            "violation_types": sorted(set(violation_types)),
            "is_duplicate": is_duplicate,
            "is_miscategorized": miscategorized,
            "is_stuck": stuck,
            "difficulty": "hard" if hard else "easy",
        }
        records.append(record)
        truth.append(label)

    return records, truth


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--count", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data")
    args = ap.parse_args(argv)

    records, truth = generate(args.count, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "records.jsonl", "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")
    with open(out / "ground_truth.jsonl", "w", encoding="utf-8") as fh:
        for t in truth:
            fh.write(json.dumps(t) + "\n")
    with open(out / "sample_records.json", "w", encoding="utf-8") as fh:
        json.dump(records[:100], fh, indent=2)
    print(f"wrote {len(records)} records (seed={args.seed}) to {out}/")


if __name__ == "__main__":
    main()
