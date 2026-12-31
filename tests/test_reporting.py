"""Check that the findings, chart and summary agree about overlapping flags."""

import json
from pathlib import Path

from spendops.analysis import analyze, render_markdown
from spendops.dashboard import build
from spendops.generator import generate

ROOT = Path(__file__).resolve().parents[1]


def test_count_exposure_once_even_if_both_flags_apply():
    records, labels = generate(3)
    for record, label, flags in zip(
        records,
        labels,
        [["over_limit", "duplicate"], ["over_limit"], ["missing_receipt"]],
        strict=True,
    ):
        record["amount"] = 100
        label.update(
            is_policy_violation=True,
            violation_types=flags,
            is_duplicate="duplicate" in flags,
            is_stuck=False,
            is_miscategorized=False,
        )
    report = analyze(records, labels)
    assert report["friction_totals"]["dollars_at_risk"] == 200
    assert report["friction_totals"]["records_with_any_friction"] == 3
    assert report["friction_totals"]["extra_hours_beyond_review"] == 0.3
    assert "$200.00" in render_markdown(report)
    assert sum(row["count"] for row in report["friction_causes"]) == 4


def test_dashboard_has_no_visible_bar_for_zero_work():
    report = analyze([], [])
    results = json.loads((ROOT / "eval/results.json").read_text(encoding="utf-8"))
    page = build(report, results)
    assert page.count("width:0.0%") == len(report["friction_causes"])
    assert "0 records" in render_markdown(report)
    assert "92.0%" in page and "90.5%" in page


def test_checked_in_findings_match_the_seeded_dataset():
    findings = analyze(*generate(10_000, seed=42))
    assert findings == json.loads((ROOT / "analysis/findings.json").read_text(encoding="utf-8"))
    assert render_markdown(findings) == (ROOT / "analysis/findings.md").read_text(encoding="utf-8")


def test_published_dashboard_matches_saved_results_and_stays_static():
    # Latencies vary across runs, so reproduce the release using the saved measurements.
    findings = json.loads((ROOT / "analysis/findings.json").read_text(encoding="utf-8"))
    results = json.loads((ROOT / "eval/results.json").read_text(encoding="utf-8"))
    page = (ROOT / "dashboard/index.html").read_text(encoding="utf-8")
    assert page == build(findings, results)
    policy = (
        '<meta http-equiv="Content-Security-Policy" content="'
        "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
        '">'
    )
    assert page.split('<meta charset="utf-8">', 1)[1].lstrip().startswith(policy)
    assert "<script" not in page.lower()
