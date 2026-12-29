"""AWS Lambda handler wrapping the intake pipeline.

Two invocation shapes:

- Direct / API:  {"record": {...}} or {"records": [...]}  -> per-record
  decisions (category, flags, approval-queue routing) as JSON.
- EventBridge schedule (no record payload): a heartbeat run that processes
  a small deterministic sample batch and, when TABLE_NAME is set and boto3
  is available (it is, in the Lambda runtime), persists structured run
  evidence to DynamoDB — the same evidence pattern as aws-operations-poc.

Locally (no AWS), import and call ``handler(event, None)`` directly; the
DynamoDB write is skipped when boto3 or TABLE_NAME is absent.
"""

from __future__ import annotations

import json
import os
import time
import uuid

from .generator import generate
from .pipeline import process_batch


def _persist_evidence(summary: dict) -> str:
    table_name = os.environ.get("TABLE_NAME")
    if not table_name:
        return "skipped-no-table"
    try:
        import boto3  # available in the Lambda runtime; optional locally
    except ImportError:
        return "skipped-no-boto3"
    table = boto3.resource("dynamodb").Table(table_name)
    table.put_item(
        Item={
            "run_id": summary["run_id"],
            "timestamp": summary["timestamp"],
            "processed": summary["processed"],
            "flagged": summary["flagged"],
            "total_cost_usd": str(summary["total_cost_usd"]),
        }
    )
    return "written"


def handler(event, context=None):
    event = event or {}
    mode = "intake"
    if "records" in event:
        records = event["records"]
    elif "record" in event:
        records = [event["record"]]
    else:
        mode = "scheduled_sample"
        records, _truth = generate(25, seed=7)

    results = process_batch(records)
    summary = {
        "run_id": str(uuid.uuid4()),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": mode,
        "processed": len(results),
        "flagged": sum(1 for r in results if r["decision"] == "approval_queue"),
        "auto_approve_eligible": sum(
            1 for r in results if r["decision"] == "auto_approve_eligible"
        ),
        "total_cost_usd": round(sum(r["cost_usd"] for r in results), 6),
    }
    if mode == "scheduled_sample":
        summary["evidence"] = _persist_evidence(summary)
    print(json.dumps({"event": "spend_ops_run", **summary}))
    return {"statusCode": 200, "body": json.dumps({**summary, "results": results})}
