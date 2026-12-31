"""Static dashboard generator: findings + eval results -> one HTML file.

No server, no JavaScript dependencies — open dashboard/index.html in any
browser. Regenerated from the real JSON outputs every time it runs.

Run:  python -m spendops.dashboard
"""

from __future__ import annotations

import html
import json
from pathlib import Path


def _bar(label: str, value: float, max_value: float, display: str, color: str) -> str:
    pct = 100.0 * value / max_value if max_value else 0.0
    return (
        f'<div class="bar-row"><span class="bar-label">{html.escape(label)}</span>'
        f'<span class="bar-track"><span class="bar-fill" style="width:{pct:.1f}%;'
        f'background:{color}"></span></span><span class="bar-value">{display}</span></div>'
    )


def build(findings: dict, results: dict) -> str:
    r, b = results["router"], results["single_tier_baseline"]
    causes = findings["friction_causes"]
    max_hours = max(c["est_hours"] for c in causes) or 1
    auto_hours = findings["dataset"]["records"] * r["avg_latency_ms"] / 1000.0 / 3600.0
    cause_bars = "\n".join(
        _bar(
            c["cause"].split(" (")[0],
            c["est_hours"],
            max_hours,
            f"{c['count']:,} items · {c['est_hours']:,.1f} h · ${c['dollars_at_risk']:,.0f}",
            "#b3541e",
        )
        for c in causes
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Spend Ops Control Tower — Dashboard</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:2rem auto;max-width:960px;padding:0 1rem;color:#1c2430;background:#fafbfc}}
h1{{margin-bottom:.2rem}} .sub{{color:#5a6a7a;margin-top:0}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap;margin:1.2rem 0}}
.card{{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:1rem 1.2rem;flex:1;min-width:180px}}
.card .big{{font-size:1.7rem;font-weight:700}} .card .cap{{color:#5a6a7a;font-size:.85rem}}
.bar-row{{display:flex;align-items:center;gap:.7rem;margin:.45rem 0}}
.bar-label{{flex:0 0 250px;font-size:.9rem}} .bar-track{{flex:1;background:#e8edf2;border-radius:6px;height:16px;overflow:hidden}}
.bar-fill{{display:block;height:100%}} .bar-value{{flex:0 0 300px;font-size:.85rem;color:#33475b}}
table{{border-collapse:collapse;background:#fff;border:1px solid #dde3ea;border-radius:10px;overflow:hidden}}
th,td{{padding:.5rem .9rem;border-bottom:1px solid #eef1f4;text-align:right}} th:first-child,td:first-child{{text-align:left}}
footer{{color:#526172;font-size:.85rem;margin-top:2rem}}
.table-wrap{{overflow-x:auto}}
@media(max-width:700px){{
  .bar-row{{display:grid;gap:.35rem;margin:1rem 0}}
  .bar-track{{height:12px}}
  .bar-label{{font-weight:600}}
  .card{{min-width:130px}}
}}
</style></head><body>
<h1>Spend Ops Control Tower</h1>
<p class="sub">Version 1 · Fixed rules on synthetic expenses · Product Operations case study</p>
<div class="cards">
<div class="card"><div class="big">{findings["dataset"]["records"]:,}</div><div class="cap">records investigated (90 days)</div></div>
<div class="card"><div class="big">{findings["manual_baseline"]["review_hours"]:,.0f} h</div><div class="cap">manual review baseline (${findings["manual_baseline"]["review_cost_usd"]:,.0f})</div></div>
<div class="card"><div class="big">{findings["friction_totals"]["extra_hours_beyond_review"]:,.0f} h</div><div class="cap">extra friction hours / quarter</div></div>
<div class="card"><div class="big">${findings["friction_totals"]["dollars_at_risk"]:,.0f}</div><div class="cap">over-limit + duplicate $ at risk</div></div>
</div>
<h2>Where the friction is (extra hours by cause)</h2>
{cause_bars}
<h2>Rule comparison on {results["gold_set"]["size"]} labeled cases</h2>
<div class="table-wrap" role="region" aria-label="Rule comparison" tabindex="0"><table>
<tr><th>Strategy</th><th>Categorization accuracy</th><th>Policy F1</th><th>Precision</th><th>Recall</th><th>Cost / task</th><th>Avg latency</th></tr>
<tr><td>Model router (cheap + strong tiers)</td><td>{r["categorization_accuracy"]:.1%}</td><td>{r["policy_f1"]:.3f}</td><td>{r["policy_precision"]:.3f}</td><td>{r["policy_recall"]:.3f}</td><td>${r["avg_cost_per_task_usd"]:.4f}</td><td>{r["avg_latency_ms"]} ms</td></tr>
<tr><td>Single-tier baseline (cheap only)</td><td>{b["categorization_accuracy"]:.1%}</td><td>{b["policy_f1"]:.3f}</td><td>{b["policy_precision"]:.3f}</td><td>{b["policy_recall"]:.3f}</td><td>${b["avg_cost_per_task_usd"]:.4f}</td><td>{b["avg_latency_ms"]} ms</td></tr>
</table></div>
<p>The router sent {r["tier_split"].get("cheap", 0)} cases to the first set of rules and
{r["tier_split"].get("strong", 0)} to the second. Every flagged expense requires human review.</p>
<p>The measured speed implies about {auto_hours:.2f} hours of computing time for the full dataset.
Review hours and costs are estimates. Over-limit and duplicate amounts count each record once
in the combined total.</p>
<footer>Generated by <code>python -m spendops.dashboard</code> from analysis/findings.json and eval/results.json.</footer>
</body></html>
"""


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    findings = json.loads((root / "analysis/findings.json").read_text(encoding="utf-8"))
    results = json.loads((root / "eval/results.json").read_text(encoding="utf-8"))
    out = root / "dashboard"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(build(findings, results), encoding="utf-8")
    print("dashboard written to dashboard/index.html")


if __name__ == "__main__":
    main()
