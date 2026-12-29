"""Rules vs. a real model on hand-labeled messy expenses.

    python -m spendops.messy_eval --split dev            # replay stored replies
    python -m spendops.messy_eval --split dev --live     # call the model
    python -m spendops.messy_eval --split final --live   # once, prompt frozen
    python -m spendops.messy_eval --split dev --rules-only

The first live final run freezes the prompt, settings and labels. After that
a changed prompt or label is refused rather than quietly rescored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from itertools import pairwise
from pathlib import Path

from .catalog import CATEGORIES
from .llm import (
    ROOT,
    SMALL,
    STRONG,
    OllamaBackend,
    UnsureRouter,
    build_request,
    installed_digests,
    ollama_send,
)
from .router import ModelRouter

DATA = ROOT / "data" / "messy"
OUT = ROOT / "eval" / "messy"


def load(split: str) -> tuple[list[dict], dict[str, str]]:
    records = [
        json.loads(x) for x in (DATA / "records.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    wanted = set(json.loads((DATA / "split.json").read_text(encoding="utf-8"))[split])
    labels = json.loads((DATA / "labels.json").read_text(encoding="utf-8"))["labels"]
    return [r for r in records if r["record_id"] in wanted], labels


def fingerprint(labels: dict[str, str]) -> str:
    blank = dict(record_type="", vendor="", description="", amount=0, currency="", department="")
    setup = [build_request(m, blank) for m in (SMALL, STRONG)] + [labels]
    return hashlib.sha256(json.dumps(setup, sort_keys=True).encode()).hexdigest()


def check_freeze(labels: dict[str, str], path: Path, create: bool) -> None:
    now = fingerprint(labels)
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8"))["fingerprint"] != now:
            raise SystemExit(
                "The prompt, settings or labels changed after the final run. "
                "Refusing to rescore it."
            )
    elif create:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"fingerprint": now}) + "\n", encoding="utf-8")


def wilson(right: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p, d = right / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4)]


def paired_p(first_only: int, second_only: int) -> float:
    """Exact two-sided McNemar test on the records where just one was right."""
    n = first_only + second_only
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(first_only, second_only) + 1)) / 2**n
    return min(1.0, 2 * tail)


def _limit_errors(known: list[dict], results: dict[str, dict], labels: dict[str, str]) -> dict:
    def over(record, category):
        return category is not None and record["amount"] > CATEGORIES[category]["limit"]

    pairs = [
        (over(r, results[r["record_id"]]["category"]), over(r, labels[r["record_id"]]))
        for r in known
    ]
    return {
        "false_over_limit_flags": sum(p and not t for p, t in pairs),
        "missed_over_limit_flags": sum(t and not p for p, t in pairs),
    }


def _wrong_answers(
    known: list[dict], results: dict[str, dict], labels: dict[str, str], right: set[str]
) -> list[dict]:
    return [
        {
            "record_id": r["record_id"],
            "vendor": r["vendor"],
            "description": r["description"],
            "label": labels[r["record_id"]],
            "answer": results[r["record_id"]]["category"],
        }
        for r in known
        if r["record_id"] not in right
    ]


def _execution_stats(results: dict[str, dict]) -> dict:
    n = len(results)
    return {
        "avg_latency_ms": round(sum(x["latency_ms"] for x in results.values()) / n, 1),
        "escalated": sum(len(x.get("tiers", [])) > 1 for x in results.values()),
        "problems": sum(bool(x.get("problem")) for x in results.values()),
    }


def _split_records(
    records: list[dict], results: dict[str, dict], labels: dict[str, str]
) -> tuple[list[dict], list[dict]]:
    ids = {r["record_id"] for r in records}
    if not records or len(ids) != len(records) or ids != results.keys():
        raise ValueError("Expected one result per unique expense in a nonempty split.")
    known = [r for r in records if labels[r["record_id"]] in CATEGORIES]
    vague = [r for r in records if labels[r["record_id"]] not in CATEGORIES]
    return known, vague


def score(records: list[dict], results: dict[str, dict], labels: dict[str, str]) -> dict:
    known, vague = _split_records(records, results, labels)
    right = {
        r["record_id"]
        for r in known
        if results[r["record_id"]]["category"] == labels[r["record_id"]]
    }
    auto = [r for r in records if not results[r["record_id"]]["unsure"]]

    return {
        "accuracy": round(len(right) / len(known), 4) if known else None,
        "correct": len(right),
        "answerable": len(known),
        "accuracy_95": wilson(len(right), len(known)),
        "handled_without_a_person": len(auto),
        "accuracy_when_handled_alone": round(
            sum(r["record_id"] in right for r in auto) / len(auto), 4
        )
        if auto
        else None,
        "no_answer_records": len(vague),
        "no_answer_records_sent_to_a_person": sum(results[r["record_id"]]["unsure"] for r in vague),
        **_limit_errors(known, results, labels),
        **_execution_stats(results),
        "wrong": _wrong_answers(known, results, labels, right),
    }


def rules_classify(record: dict) -> dict:
    """Version 1 router, unchanged. It has no way to say it is unsure."""
    routed = ModelRouter().classify(record)
    return {
        "category": routed["category"],
        "unsure": False,
        "problem": None,
        "latency_ms": routed["latency_ms"],
    }


def run(
    split: str, send=None, rules_only: bool = False, with_strong: bool = False, out: Path = OUT
) -> dict:
    records, labels = load(split)
    if split == "final" and not rules_only:
        check_freeze(labels, out / "freeze.json", create=send is not None)
    setups = {"rules": rules_classify}
    if not rules_only:
        store = out / "responses.jsonl"
        small = OllamaBackend(SMALL, store, send)
        setups["small_model"] = UnsureRouter(small).classify
        if with_strong:
            strong = OllamaBackend(STRONG, store, send)
            setups["small_then_strong"] = UnsureRouter(small, strong).classify
    results = {name: {r["record_id"]: f(r) for r in records} for name, f in setups.items()}
    report: dict = {
        "split": split,
        "records": len(records),
        "models": {"small": SMALL, **({"strong": STRONG} if with_strong else {})},
        "setups": {k: score(records, v, labels) for k, v in results.items()},
        "comparisons": {},
    }
    names = list(setups)
    for a, b in pairwise(names):
        ids = [r["record_id"] for r in records if labels[r["record_id"]] in CATEGORIES]
        hit = {s: {i for i in ids if results[s][i]["category"] == labels[i]} for s in (a, b)}
        only_a, only_b = len(hit[a] - hit[b]), len(hit[b] - hit[a])
        report["comparisons"][f"{a} vs {b}"] = {
            f"only_{a}_right": only_a,
            f"only_{b}_right": only_b,
            "p_value": round(paired_p(only_a, only_b), 5),
        }
    return report


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--split", choices=["dev", "final"], required=True)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="call the local models")
    mode.add_argument("--rules-only", action="store_true")
    ap.add_argument(
        "--with-strong",
        action="store_true",
        help="also send the small model's unsure records to the larger model",
    )
    args = ap.parse_args(argv)
    try:
        report = run(
            args.split, ollama_send if args.live else None, args.rules_only, args.with_strong
        )
    except LookupError as exc:
        sys.exit(str(exc))
    if not args.rules_only:
        OUT.mkdir(parents=True, exist_ok=True)
        if args.live:
            (OUT / "models.json").write_text(
                json.dumps(installed_digests(), indent=2) + "\n", encoding="utf-8"
            )
        (OUT / f"{args.split}.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    for name, s in report["setups"].items():
        low, high = s["accuracy_95"]
        print(
            f"{name:18} {s['correct']}/{s['answerable']} right ({s['accuracy']:.1%}, "
            f"95% range {low:.0%}-{high:.0%}), {s['handled_without_a_person']}/"
            f"{report['records']} handled without a person, "
            f"{s['avg_latency_ms'] / 1000:.2f}s each, {s['problems']} problems"
        )
    for name, c in report["comparisons"].items():
        print(f"{name}: p {'< 0.0001' if c['p_value'] < 0.0001 else '= ' + str(c['p_value'])}")


if __name__ == "__main__":
    main()
