"""Policy engine: checks a (predicted) categorized record against the policy book.

Flags are raised BEFORE approval. Any flagged record is routed to the
human approval queue by the pipeline — flagged items are never auto-approved.
"""

from __future__ import annotations

from .catalog import CATEGORIES, RECEIPT_REQUIRED_ABOVE


def duplicate_key(record: dict):
    """Identity used for duplicate detection within a batch."""
    if record.get("invoice_number"):
        return ("invoice", record["vendor"].strip().lower(), record["invoice_number"])
    return ("txn", record["vendor"].strip().lower(), record["amount"], record["submitted_at"][:10])


def check_policy(record: dict, predicted_category: str, seen_keys: set) -> list[dict]:
    flags = []
    limit = CATEGORIES[predicted_category]["limit"]
    amount = record["amount"]

    if amount > limit:
        flags.append(
            {
                "type": "over_limit",
                "detail": f"amount ${amount:,.2f} exceeds {predicted_category} limit ${limit:,.2f}",
            }
        )
    if amount > RECEIPT_REQUIRED_ABOVE and not record.get("receipt_attached"):
        flags.append(
            {
                "type": "missing_receipt",
                "detail": f"no receipt attached for ${amount:,.2f} "
                f"(required above ${RECEIPT_REQUIRED_ABOVE:,.2f})",
            }
        )
    key = duplicate_key(record)
    if key in seen_keys:
        flags.append(
            {
                "type": "duplicate",
                "detail": "same vendor + invoice number (or vendor/amount/day) "
                "already seen in this batch",
            }
        )
    seen_keys.add(key)

    if predicted_category != record.get("category_recorded"):
        flags.append(
            {
                "type": "category_mismatch",
                "detail": f"recorded as {record.get('category_recorded')!r}, "
                f"classified as {predicted_category!r} — needs recoding",
            }
        )
    return flags
