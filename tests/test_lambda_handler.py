"""Exercise direct intake and scheduled evidence writes without contacting AWS."""

import json
import sys
from unittest.mock import Mock

from spendops import lambda_handler
from spendops.generator import generate


def test_empty_batch_does_not_trigger_a_scheduled_run(monkeypatch):
    persist = Mock(return_value="written")
    monkeypatch.setattr(lambda_handler, "_persist_evidence", persist)

    body = json.loads(lambda_handler.handler({"records": []})["body"])

    persist.assert_not_called()
    assert body["mode"] == "intake"
    assert body["processed"] == body["flagged"] == body["auto_approve_eligible"] == 0
    assert body["results"] == []


def test_single_record_goes_to_review_without_logging_details(monkeypatch, capsys):
    monkeypatch.delenv("TABLE_NAME", raising=False)
    [record], _ = generate(1)
    record.update(amount=99999.0, receipt_attached=False)

    body = json.loads(lambda_handler.handler({"record": record})["body"])

    assert body["processed"] == body["flagged"] == 1
    assert body["auto_approve_eligible"] == 0
    [result] = body["results"]
    assert result["decision"] == "approval_queue"
    assert {"over_limit", "missing_receipt"} <= set(result["flag_types"])
    log = capsys.readouterr().out
    assert json.loads(log)["run_id"] == body["run_id"]
    assert record["record_id"] not in log
    assert record["vendor"] not in log


def test_scheduled_run_persists_only_summary_fields(monkeypatch):
    boto3 = Mock()
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setenv("TABLE_NAME", "test-runs")

    body = json.loads(lambda_handler.handler({"source": "aws.events"})["body"])

    assert body["mode"] == "scheduled_sample"
    assert body["evidence"] == "written"
    assert body["processed"] == len(body["results"]) == 25
    flagged = sum(r["decision"] == "approval_queue" for r in body["results"])
    assert body["flagged"] == flagged
    assert body["auto_approve_eligible"] == 25 - flagged
    boto3.resource.assert_called_once_with("dynamodb")
    table = boto3.resource.return_value.Table
    table.assert_called_once_with("test-runs")
    table.return_value.put_item.assert_called_once_with(
        Item={
            "run_id": body["run_id"],
            "timestamp": body["timestamp"],
            "processed": 25,
            "flagged": flagged,
            "total_cost_usd": str(body["total_cost_usd"]),
        }
    )
