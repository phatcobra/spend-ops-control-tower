# Investigation findings — where the time and risk actually are

Dataset: **10,000 synthetic records**, $18,566,688.18 of spend over 90 days (card transactions, invoices, procurement requests).

## Manual baseline (stated assumptions)

- Manual review: 6 min/record → **1,000.0 hours** ($45,000.00 at $45/h loaded).
- Rework: 15 min per miscategorized record; 20 min chasing each missing receipt; 30 min/week following up each stuck approval.

## Top friction causes (sized)

| Cause | Count | $ involved | Extra hours | Note |
|---|---:|---:|---:|---|
| Stuck approvals (pending > threshold, planted SLA breach) | 941 | $1,728,910.09 | 897.3 | avg 13.4 days in approval vs 5-day threshold |
| Missing receipts (required above $75) | 650 | $1,266,024.51 | 216.7 | audit exposure plus per-item chase time |
| Miscategorized spend (recorded category != true category) | 793 | $1,593,653.65 | 198.2 | surfaces at month-end close; each one is recode + re-approval rework |
| Over-policy-limit spend | 494 | $3,638,795.27 | 0.0 | spend that should have been stopped or escalated before approval |
| Duplicate invoices (same vendor + invoice number resubmitted) | 161 | $365,260.34 | 0.0 | double-payment risk if both copies clear approval |

**Totals:** 2,715 records carry at least one friction type; 1,312.2 extra hours/quarter beyond basic review; $4,004,055.61 in over-limit + duplicate spend that should never clear as-is.

_Synthetic data, planted friction, ground truth known by construction — the point is the method: baseline first, causes sized, then build the fix._
