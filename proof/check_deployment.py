"""Deployment proof for Spend Ops Control Tower.

--local (default): invokes the Lambda handler directly in-process with a
known flagged record and a known clean record, and verifies the decisions.
This is a real execution of the exact code the Lambda runs — it is NOT a
claim that anything is deployed to AWS.

--live: invokes the deployed function with the optional AWS SDK and verifies the
response. Requires a completed deploy (see README) and AWS credentials.
Reports failures without logging remote payloads or account identifiers.

Exit code 0 = PASS, 1 = FAIL.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import closing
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
    results = body.get("results") if isinstance(body, dict) else None
    if (
        not isinstance(results, list)
        or len(results) != 2
        or not all(isinstance(r, dict) for r in results)
    ):
        return False, ["expected exactly two decisions"]
    by_id = {r["record_id"]: r for r in results if isinstance(r.get("record_id"), str)}
    flagged = by_id.get("PROOF-001", {})
    clean = by_id.get("PROOF-002", {})
    if (
        flagged.get("decision") != "approval_queue"
        or flagged.get("has_policy_violation") is not True
    ):
        return False, ["flagged record mishandled"]
    if (
        clean.get("decision") != "auto_approve_eligible"
        or clean.get("has_policy_violation") is not False
    ):
        return False, ["clean record mishandled"]
    return True, [
        "flagged record (over-limit + missing receipt) routed to approval queue",
        "clean record marked auto-approve eligible",
    ]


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


def _invoke(client, function_name: str) -> dict:
    response = client.invoke(
        FunctionName=function_name,
        InvocationType="RequestResponse",
        Payload=json.dumps({"records": [FLAGGED, CLEAN]}).encode(),
    )
    with closing(response["Payload"]) as payload:
        if response.get("StatusCode") != 200 or "FunctionError" in response:
            raise ValueError("Lambda invocation failed")
        raw = payload.read(65537)
    if len(raw) > 65536:
        raise ValueError("oversized proof response")
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or envelope.get("statusCode") != 200:
        raise ValueError("unexpected handler status")
    return json.loads(envelope["body"])


def live_proof(function_name: str, region: str) -> int:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", function_name) or not re.fullmatch(
        r"[a-z]{2}(?:-[a-z]+){1,3}-\d+", region
    ):
        print("LIVE PROOF: FAIL - invalid function name or region")
        return 1
    try:
        import boto3
    except ImportError:
        print("LIVE PROOF: FAIL - optional deploy dependencies are required")
        return 1
    try:
        config = boto3.session.Config(
            connect_timeout=5,
            read_timeout=70,
            retries={"total_max_attempts": 1},
            ignore_configured_endpoint_urls=True,
        )
        with closing(boto3.client("lambda", region_name=region, config=config)) as client:
            ok, notes = _verify(_invoke(client, function_name))
    except Exception as exc:
        # At the CLI boundary an SDK exception may embed private cloud identifiers.
        # Fail the job and report only the error class, never the provider message.
        print(f"LIVE PROOF: FAIL - invocation or response error ({type(exc).__name__})")
        return 1
    for note in notes:
        print(f"  - {note}")
    print("LIVE PROOF:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="check the deployed AWS function")
    mode.add_argument("--local", action="store_true", help="run the in-process proof (default)")
    ap.add_argument("--function", default="spend-ops-control-tower-intake")
    ap.add_argument("--region", default="us-east-2")
    args = ap.parse_args()
    sys.exit(live_proof(args.function, args.region) if args.live else local_proof())
