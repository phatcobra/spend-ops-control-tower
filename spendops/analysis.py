"""Investigation layer: turn the raw spend data into a sized findings report.

Every assumption is a named constant below, stated in the output, so a
reader can disagree with a number and recompute — nothing is buried.

Run:  python -m spendops.analysis
Outputs: analysis/findings.json and analysis/findings.md
"""

from __future__ import annotations

import json
from pathlib import Path

# --- Stated manual-baseline assumptions (per dataset period, 90 days) -----
MANUAL_REVIEW_MINUTES_PER_RECORD = 6.0  # a human opens, codes, checks each record
REWORK_MINUTES_PER_MISCATEGORIZED = 15.0  # find it at close, recode, re-approve
CHASE_MINUTES_PER_MISSING_RECEIPT = 20.0  # emails + follow-ups to get the receipt
FOLLOWUP_MINUTES_PER_STUCK_PER_WEEK = 30.0  # status-chasing on a stalled approval
LOADED_HOURLY_RATE_USD = 45.0  # blended finance/ops time
STUCK_THRESHOLD_DAYS = 5.0


def _policy_exposure(records: list[dict], t: dict[str, dict]) -> tuple[float, dict[str, dict]]:
    violations = [r for r in records if t[r["record_id"]]["is_policy_violation"]]
    # Per-cause totals overlap. Count each flagged record once in the combined exposure.
    at_risk = sum(
        r["amount"]
        for r in violations
        if {"over_limit", "duplicate"}.intersection(t[r["record_id"]]["violation_types"])
    )

    by_type: dict[str, dict] = {}
    for r in violations:
        for vt in t[r["record_id"]]["violation_types"]:
            d = by_type.setdefault(vt, {"count": 0, "dollars": 0.0})
            d["count"] += 1
            d["dollars"] += r["amount"]

    return at_risk, by_type


def _has_friction(label: dict) -> bool:
    return label["is_policy_violation"] or label["is_stuck"] or label["is_miscategorized"]


def analyze(records: list[dict], truth: list[dict]) -> dict:
    t = {x["record_id"]: x for x in truth}
    n = len(records)

    stuck = [r for r in records if t[r["record_id"]]["is_stuck"]]
    miscat = [r for r in records if t[r["record_id"]]["is_miscategorized"]]
    dupes = [r for r in records if t[r["record_id"]]["is_duplicate"]]
    at_risk, by_type = _policy_exposure(records, t)
    stuck_hours = (
        sum(FOLLOWUP_MINUTES_PER_STUCK_PER_WEEK * (r["days_in_approval"] / 7.0) for r in stuck)
        / 60.0
    )
    miscat_hours = len(miscat) * REWORK_MINUTES_PER_MISCATEGORIZED / 60.0
    receipt_hours = (
        by_type.get("missing_receipt", {"count": 0})["count"]
        * CHASE_MINUTES_PER_MISSING_RECEIPT
        / 60.0
    )
    manual_hours = n * MANUAL_REVIEW_MINUTES_PER_RECORD / 60.0

    causes = [
        {
            "cause": "Stuck approvals (pending > threshold, planted SLA breach)",
            "count": len(stuck),
            "dollars_at_risk": round(sum(r["amount"] for r in stuck), 2),
            "est_hours": round(stuck_hours, 1),
            "detail": f"avg {sum(r['days_in_approval'] for r in stuck) / max(1, len(stuck)):.1f} days in approval vs {STUCK_THRESHOLD_DAYS:.0f}-day threshold",
        },
        {
            "cause": "Miscategorized spend (recorded category != true category)",
            "count": len(miscat),
            "dollars_at_risk": round(sum(r["amount"] for r in miscat), 2),
            "est_hours": round(miscat_hours, 1),
            "detail": "surfaces at month-end close; each one is recode + re-approval rework",
        },
        {
            "cause": "Missing receipts (required above $75)",
            "count": by_type.get("missing_receipt", {"count": 0})["count"],
            "dollars_at_risk": round(
                by_type.get("missing_receipt", {"dollars": 0.0})["dollars"], 2
            ),
            "est_hours": round(receipt_hours, 1),
            "detail": "audit exposure plus per-item chase time",
        },
        {
            "cause": "Over-policy-limit spend",
            "count": by_type.get("over_limit", {"count": 0})["count"],
            "dollars_at_risk": round(by_type.get("over_limit", {"dollars": 0.0})["dollars"], 2),
            "est_hours": 0.0,
            "detail": "spend that should have been stopped or escalated before approval",
        },
        {
            "cause": "Duplicate invoices (same vendor + invoice number resubmitted)",
            "count": len(dupes),
            "dollars_at_risk": round(sum(r["amount"] for r in dupes), 2),
            "est_hours": 0.0,
            "detail": "double-payment risk if both copies clear approval",
        },
    ]
    causes.sort(key=lambda c: (c["est_hours"], c["dollars_at_risk"]), reverse=True)

    return {
        "dataset": {
            "records": n,
            "total_spend_usd": round(sum(r["amount"] for r in records), 2),
            "period_days": 90,
        },
        "assumptions": {
            "manual_review_minutes_per_record": MANUAL_REVIEW_MINUTES_PER_RECORD,
            "rework_minutes_per_miscategorized": REWORK_MINUTES_PER_MISCATEGORIZED,
            "chase_minutes_per_missing_receipt": CHASE_MINUTES_PER_MISSING_RECEIPT,
            "followup_minutes_per_stuck_per_week": FOLLOWUP_MINUTES_PER_STUCK_PER_WEEK,
            "loaded_hourly_rate_usd": LOADED_HOURLY_RATE_USD,
            "stuck_threshold_days": STUCK_THRESHOLD_DAYS,
        },
        "manual_baseline": {
            "review_hours": round(manual_hours, 1),
            "review_cost_usd": round(manual_hours * LOADED_HOURLY_RATE_USD, 2),
        },
        "friction_causes": causes,
        "friction_totals": {
            "records_with_any_friction": sum(map(_has_friction, truth)),
            "extra_hours_beyond_review": round(stuck_hours + miscat_hours + receipt_hours, 1),
            "dollars_at_risk": round(at_risk, 2),
        },
    }


def render_markdown(f: dict) -> str:
    a = f["assumptions"]
    lines = [
        "# Where spend reviews take extra time",
        "",
        f"The dataset covers **{f['dataset']['records']:,} synthetic records** and "
        f"${f['dataset']['total_spend_usd']:,.2f} of spend over {f['dataset']['period_days']} days "
        "(card transactions, invoices, procurement requests).",
        "",
        "## Manual baseline (stated assumptions)",
        "",
        f"- At {a['manual_review_minutes_per_record']:.0f} minutes per record, manual review takes "
        f"**{f['manual_baseline']['review_hours']:,.1f} hours** "
        f"(${f['manual_baseline']['review_cost_usd']:,.2f} at ${a['loaded_hourly_rate_usd']:.0f}/h loaded).",
        f"- Allow {a['rework_minutes_per_miscategorized']:.0f} minutes to recode an expense, "
        f"{a['chase_minutes_per_missing_receipt']:.0f} minutes to request a missing receipt and "
        f"{a['followup_minutes_per_stuck_per_week']:.0f} minutes per week to follow up on a stalled approval.",
        "",
        "## Estimated workload by cause",
        "",
        "| Cause | Count | $ involved | Extra hours | Note |",
        "|---|---:|---:|---:|---|",
    ]
    for c in f["friction_causes"]:
        lines.append(
            f"| {c['cause']} | {c['count']:,} | ${c['dollars_at_risk']:,.2f} | "
            f"{c['est_hours']:,.1f} | {c['detail']} |"
        )
    t = f["friction_totals"]
    lines += [
        "",
        f"**{t['records_with_any_friction']:,} records** have at least one issue. "
        f"The estimated extra workload is **{t['extra_hours_beyond_review']:,.1f} hours** per quarter.",
        "",
        f"Over-limit and duplicate records total **${t['dollars_at_risk']:,.2f}**. "
        "A record flagged for both appears in both rows and counts once in this total. "
        "The amount measures synthetic exposure. Actual losses and savings are unknown.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    with (root / "data/records.jsonl").open(encoding="utf-8") as stream:
        records = [json.loads(line) for line in stream]
    with (root / "data/ground_truth.jsonl").open(encoding="utf-8") as stream:
        truth = [json.loads(line) for line in stream]
    findings = analyze(records, truth)
    out = root / "analysis"
    out.mkdir(exist_ok=True)
    (out / "findings.json").write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
    (out / "findings.md").write_text(render_markdown(findings), encoding="utf-8")
    print(
        f"findings: {findings['dataset']['records']} records, "
        f"{findings['friction_totals']['records_with_any_friction']} with friction"
    )


if __name__ == "__main__":
    main()
