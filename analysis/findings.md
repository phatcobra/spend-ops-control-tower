# Where spend reviews take extra time

The dataset covers **10,000 synthetic records** and $18,566,688.18 of spend over 90 days (card transactions, invoices, procurement requests).

## Manual baseline (stated assumptions)

- At 6 minutes per record, manual review takes **1,000.0 hours** ($45,000.00 at $45/h loaded).
- Allow 15 minutes to recode an expense, 20 minutes to request a missing receipt and 30 minutes per week to follow up on a stalled approval.

## Estimated workload by cause

| Cause | Count | $ involved | Extra hours | Note |
|---|---:|---:|---:|---|
| Stuck approvals (pending > threshold, planted SLA breach) | 941 | $1,728,910.09 | 897.3 | avg 13.4 days in approval vs 5-day threshold |
| Missing receipts (required above $75) | 650 | $1,266,024.51 | 216.7 | audit exposure plus per-item chase time |
| Miscategorized spend (recorded category != true category) | 793 | $1,593,653.65 | 198.2 | surfaces at month-end close; each one is recode + re-approval rework |
| Over-policy-limit spend | 494 | $3,638,795.27 | 0.0 | spend that should have been stopped or escalated before approval |
| Duplicate invoices (same vendor + invoice number resubmitted) | 161 | $365,260.34 | 0.0 | double-payment risk if both copies clear approval |

**2,715 records** have at least one issue. The estimated extra workload is **1,312.2 hours** per quarter.

Over-limit and duplicate records total **$3,985,177.70**. A record flagged for both appears in both rows and counts once in this total. The amount measures synthetic exposure. Actual losses and savings are unknown.
