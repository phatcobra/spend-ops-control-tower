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
MANUAL_REVIEW_MINUTES_PER_RECORD = 6.0     # a human opens, codes, checks each record
REWORK_MINUTES_PER_MISCATEGORIZED = 15.0   # find it at close, recode, re-approve
CHASE_MINUTES_PER_MISSING_RECEIPT = 20.0   # emails + follow-ups to get the receipt
FOLLOWUP_MINUTES_PER_STUCK_PER_WEEK = 30.0 # status-chasing on a stalled approval
LOADED_HOURLY_RATE_USD = 45.0              # blended finance/ops time
STUCK_THRESHOLD_DAYS = 5.0


def analyze(records: list[dict], truth: list[dict]) -> dict:
    t = {x["record_id"]: x for x in truth}
    n = len(records)
    by_id = {r["record_id"]: r for r in records}

    stuck = [r for r in records if t[r["record_id"]]["is_stuck"]]
    miscat = [r for r in records if t[r["record_id"]]["is_miscategorized"]]
    dupes = [r for r in records if t[r["record_id"]]["is_duplicate"]]
    violations = [r for r in records if t[r["record_id"]]["is_policy_violation"]]

    by_type: dict[str, dict] = {}
    for r in violations:
        for vt in t[r["record_id"]]["violation_types"]:
            d = by_type.setdefault(vt, {"count": 0, "dollars": 0.0})
            d["count"] += 1
            d["dollars"] += r["amount"]

    stuck_hours = sum(
        FOLLOWUP_MINUTES_PER_STUCK_PER_WEEK * (r["days_in_approval"] / 7.0)
        for r in stuck) / 60.0
    miscat_hours = len(miscat) * REWORK_MINUTES_PER_MISCATEGORIZED / 60.0
    receipt_hours = by_type.get("missing_receipt", {"count": 0})["count"] \
        * CHASE_MINUTES_PER_MISSING_RECEIPT / 60.0
    manual_hours = n * MANUAL_REVIEW_MINUTES_PER_RECORD / 60.0

    causes = [
        {"cause": "Stuck approvals (pending > threshold, planted SLA breach)",
         "count": len(stuck),
         "dollars_at_risk": round(sum(r["amount"] for r in stuck), 2),
         "est_hours": round(stuck_hours, 1),
         "detail": f"avg {sum(r['days_in_approval'] for r in stuck) / max(1, len(stuck)):.1f} days in approval vs {STUCK_THRESHOLD_DAYS:.0f}-day threshold"},
        {"cause": "Miscategorized spend (recorded category != true category)",
         "count": len(miscat),
         "dollars_at_risk": round(sum(r["amount"] for r in miscat), 2),
         "est_hours": round(miscat_hours, 1),
         "detail": "surfaces at month-end close; each one is recode + re-approval rework"},
        {"cause": "Missing receipts (required above $75)",
         "count": by_type.get("missing_receipt", {"count": 0})["count"],
         "dollars_at_risk": round(by_type.get("missing_receipt", {"dollars": 0.0})["dollars"], 2),
         "est_hours": round(receipt_hours, 1),
         "detail": "audit exposure plus per-item chase time"},
        {"cause": "Over-policy-limit spend",
         "count": by_type.get("over_limit", {"count": 0})["count"],
         "dollars_at_risk": round(by_type.get("over_limit", {"dollars": 0.0})["dollars"], 2),
         "est_hours": 0.0,
         "detail": "spend that should have been stopped or escalated before approval"},
        {"cause": "Duplicate invoices (same vendor + invoice number resubmitted)",
         "count": len(dupes),
         "dollars_at_risk": round(sum(r["amount"] for r in dupes), 2),
         "est_hours": 0.0,
         "detail": "double-payment risk if both copies clear approval"},
    ]
    causes.sort(key=lambda c: (c["est_hours"], c["dollars_at_risk"]), reverse=True)

    return {
        "dataset": {"records": n,
                    "total_spend_usd": round(sum(r["amount"] for r in records), 2),
                    "period_days": 90},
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
            "records_with_any_friction": sum(1 for x in truth
                                             if x["is_policy_violation"] or x["is_stuck"]
                                             or x["is_miscategorized"]),
            "extra_hours_beyond_review": round(stuck_hours + miscat_hours + receipt_hours, 1),
            "dollars_at_risk": round(sum(c["dollars_at_risk"] for c in causes
                                         if c["cause"].startswith(("Over", "Duplicate"))), 2),
        },
    }


def render_markdown(f: dict) -> str:
    a = f["assumptions"]
    lines = [
        "# Investigation findings — where the time and risk actually are",
        "",
        f"Dataset: **{f['dataset']['records']:,} synthetic records**, "
        f"${f['dataset']['total_spend_usd']:,.2f} of spend over {f['dataset']['period_days']} days "
        "(card transactions, invoices, procurement requests).",
        "",
        "## Manual baseline (stated assumptions)",
        "",
        f"- Manual review: {a['manual_review_minutes_per_record']:.0f} min/record → "
        f"**{f['manual_baseline']['review_hours']:,.1f} hours** "
        f"(${f['manual_baseline']['review_cost_usd']:,.2f} at ${a['loaded_hourly_rate_usd']:.0f}/h loaded).",
        f"- Rework: {a['rework_minutes_per_miscategorized']:.0f} min per miscategorized record; "
        f"{a['chase_minutes_per_missing_receipt']:.0f} min chasing each missing receipt; "
        f"{a['followup_minutes_per_stuck_per_week']:.0f} min/week following up each stuck approval.",
        "",
        "## Top friction causes (sized)",
        "",
        "| Cause | Count | $ involved | Extra hours | Note |",
        "|---|---:|---:|---:|---|",
    ]
    for c in f["friction_causes"]:
        lines.append(f"| {c['cause']} | {c['count']:,} | ${c['dollars_at_risk']:,.2f} | "
                     f"{c['est_hours']:,.1f} | {c['detail']} |")
    t = f["friction_totals"]
    lines += [
        "",
        f"**Totals:** {t['records_with_any_friction']:,} records carry at least one friction type; "
        f"{t['extra_hours_beyond_review']:,.1f} extra hours/quarter beyond basic review; "
        f"${t['dollars_at_risk']:,.2f} in over-limit + duplicate spend that should never clear as-is.",
        "",
        "_Synthetic data, planted friction, ground truth known by construction — "
        "the point is the method: baseline first, causes sized, then build the fix._",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    records = [json.loads(l) for l in open(root / "data/records.jsonl", encoding="utf-8")]
    truth = [json.loads(l) for l in open(root / "data/ground_truth.jsonl", encoding="utf-8")]
    findings = analyze(records, truth)
    out = root / "analysis"
    out.mkdir(exist_ok=True)
    (out / "findings.json").write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
    (out / "findings.md").write_text(render_markdown(findings), encoding="utf-8")
    print(f"findings: {findings['dataset']['records']} records, "
          f"{findings['friction_totals']['records_with_any_friction']} with friction")


if __name__ == "__main__":
    main()
