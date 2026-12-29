"""Deployment proof for Spend Ops Control Tower.

--local (default): invokes the Lambda handler directly in-process with a
known flagged record and a known clean record, and verifies the decisions.
This is a real execution of the exact code the Lambda runs — it is NOT a
claim that anything is deployed to AWS.

--live: invokes the deployed function with the AWS CLI and verifies the
response. Requires a completed deploy (see README) and AWS credentials.
Prints FAIL with the exact reason when the function is not reachable.

Exit code 0 = PASS, 1 = FAIL.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FLAGGED = {
    "record_id": "PROOF-001",
    "record_type": "invoice",
    "vendor": "Staples",
    "description": "paper toner supplies",
    "amount": 2500.0,
    "currency": "USD",
    "category_recorded": "Office Supplies",
    "submitted_at": "2026-11-01T10:00:00+00:00",
    "department": "Operations",
    "submitter": "EMP-001",
    "receipt_attached": False,
    "approval_step": "finance",
    "status": "pending",
    "days_in_approval": 1.0,
    "invoice_number": "INV-PROOF-1",
}
CLEAN = {
    "record_id": "PROOF-002",
    "record_type": "card_transaction",
    "vendor": "Staples",
    "description": "paper toner supplies",
    "amount": 60.0,
    "currency": "USD",
    "category_recorded": "Office Supplies",
    "submitted_at": "2026-11-02T10:00:00+00:00",
    "department": "Operations",
    "submitter": "EMP-001",
    "receipt_attached": True,
    "approval_step": "manager",
    "status": "pending",
    "days_in_approval": 1.0,
    "invoice_number": None,
}


def _verify(body: dict) -> tuple[bool, list[str]]:
    notes = []
    by_id = {r["record_id"]: r for r in body["results"]}
    ok = True
    flagged = by_id.get("PROOF-001", {})
    if flagged.get("decision") == "approval_queue" and flagged.get("has_policy_violation"):
        notes.append("flagged record (over-limit + missing receipt) routed to approval queue")
    else:
        ok = False
        notes.append(f"flagged record NOT handled correctly: {flagged}")
    clean = by_id.get("PROOF-002", {})
    if clean.get("decision") == "auto_approve_eligible":
        notes.append("clean record marked auto-approve eligible")
    else:
        ok = False
        notes.append(f"clean record NOT handled correctly: {clean}")
    return ok, notes


def local_proof() -> int:
    from spendops.lambda_handler import handler

    response = handler({"records": [FLAGGED, CLEAN]}, None)
    body = json.loads(response["body"])
    ok, notes = _verify(body)
    for n in notes:
        print(f"  - {n}")
    print(
        "LOCAL PROOF:",
        "PASS" if ok else "FAIL",
        "(handler executed in-process; this does not claim a live AWS deployment)",
    )
    return 0 if ok else 1


def live_proof(function_name: str, region: str) -> int:
    aws = shutil.which("aws")
    if not aws:
        print("LIVE PROOF: FAIL — aws CLI not found on PATH; cannot invoke the function.")
        return 1
    payload = json.dumps({"records": [FLAGGED, CLEAN]})
    proc = subprocess.run(
        [
            aws,
            "lambda",
            "invoke",
            "--function-name",
            function_name,
            "--region",
            region,
            "--payload",
            payload,
            "--cli-binary-format",
            "raw-in-base64-out",
            "/tmp/spend-ops-proof-out.json",
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"LIVE PROOF: FAIL — aws lambda invoke failed: {proc.stderr.strip()[:500]}")
        return 1
    body = json.loads(json.loads(Path("/tmp/spend-ops-proof-out.json").read_text())["body"])
    ok, notes = _verify(body)
    for n in notes:
        print(f"  - {n}")
    print("LIVE PROOF:", "PASS" if ok else "FAIL", f"(function {function_name} in {region})")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="check the deployed AWS function")
    ap.add_argument("--local", action="store_true", help="run the in-process proof (default)")
    ap.add_argument("--function", default="spend-ops-control-tower-intake")
    ap.add_argument("--region", default="us-east-2")
    args = ap.parse_args()
    sys.exit(live_proof(args.function, args.region) if args.live else local_proof())
