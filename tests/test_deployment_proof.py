"""Exercise the proof boundary with in-memory responses and no credentials."""

import io
import json
import sys
from unittest.mock import Mock

import pytest

from proof import check_deployment as proof
from spendops.lambda_handler import handler


def test_proof_uses_single_in_memory_invocation(monkeypatch):
    reply = handler({"records": [proof.FLAGGED, proof.CLEAN]})
    stream = io.BytesIO(json.dumps(reply).encode())
    sdk = Mock()
    monkeypatch.setitem(sys.modules, "boto3", sdk)
    client = sdk.client.return_value
    client.invoke.return_value = {"StatusCode": 200, "Payload": stream}
    assert proof.live_proof("example-function", "us-east-2") == 0
    client.invoke.assert_called_once()
    assert json.loads(client.invoke.call_args.kwargs["Payload"]) == {
        "records": [proof.FLAGGED, proof.CLEAN]
    }
    assert sdk.session.Config.call_args.kwargs["retries"] == {"total_max_attempts": 1}
    assert sdk.session.Config.call_args.kwargs["ignore_configured_endpoint_urls"]
    client.close.assert_called_once()
    assert stream.closed


@pytest.mark.parametrize(
    "function,region", [("--other=x", "us-east-2"), ("example", "us-east-2 --debug")]
)
def test_invalid_target_stops_before_sdk(monkeypatch, function, region):
    sdk = Mock()
    monkeypatch.setitem(sys.modules, "boto3", sdk)
    assert proof.live_proof(function, region) == 1
    sdk.client.assert_not_called()


@pytest.mark.parametrize(
    "extra,raw",
    [
        ({"FunctionError": "Unhandled"}, b"private"),
        ({"StatusCode": 500}, b"private"),
        ({}, b"private"),
        ({}, b'{"statusCode":500,"body":"private"}'),
        ({}, b"x" * 65537),
    ],
)
def test_bad_responses_fail_closed(monkeypatch, capsys, extra, raw):
    sdk = Mock()
    monkeypatch.setitem(sys.modules, "boto3", sdk)
    stream = io.BytesIO(raw)
    sdk.client.return_value.invoke.return_value = {"StatusCode": 200, "Payload": stream, **extra}
    assert proof.live_proof("example-function", "us-east-2") == 1
    assert stream.closed
    assert "private" not in capsys.readouterr().out


def test_duplicate_or_incomplete_decisions_fail():
    flagged = {"record_id": "PROOF-001", "decision": "approval_queue", "has_policy_violation": True}
    clean = {
        "record_id": "PROOF-002",
        "decision": "auto_approve_eligible",
        "has_policy_violation": False,
    }
    for rows in [
        [flagged, flagged],
        [flagged, clean, clean],
        [flagged],
        [flagged, None],
        [flagged, {**clean, "has_policy_violation": True}],
    ]:
        assert not proof._verify({"results": rows})[0]
