"""Model connection, checked with fake replies. Nothing here uses the network."""

import json
import socket
from unittest.mock import MagicMock

import pytest

from spendops import llm, messy_eval
from spendops.catalog import CATEGORIES
from spendops.pipeline import process_batch

REC = {
    "record_id": "T-1",
    "record_type": "card_transaction",
    "vendor": "X",
    "description": "y",
    "amount": 10.0,
    "currency": "USD",
    "department": "Sales",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.mark.parametrize(
    "origin",
    [
        "file:///etc/passwd",
        "https://localhost:443",
        "http://example.org:11434",
        "http://localhost:80@host:80",
        "http://127.0.0.1:11434/path",
        "http://localhost:80?q=1",
        "http://[::1]:65536",
        "http://127.0.0.1:0",
        "http://127.0.0.1:11434\n",
    ],
)
def test_reject_origin_before_connection(monkeypatch, origin):
    connection = MagicMock()
    monkeypatch.setattr(llm, "HOST", origin)
    monkeypatch.setattr(llm, "HTTPConnection", connection)
    with pytest.raises(SystemExit, match="loopback"):
        llm.ollama_send({})
    with pytest.raises(SystemExit, match="loopback"):
        llm.installed_digests()
    connection.assert_not_called()


@pytest.fixture
def local_server(monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(llm, "HOST", "http://localhost:11434/")
    monkeypatch.setattr(llm, "HTTPConnection", connection)
    response = connection.return_value.getresponse.return_value.__enter__.return_value
    response.status = 200
    return connection, response


def test_requests_stay_on_loopback_and_use_fixed_paths(local_server, monkeypatch):
    connection, response = local_server
    response.read.return_value = b'{"message":{"content":"sample"},"done_reason":"stop"}'
    assert llm.ollama_send({})["text"] == "sample"
    connection.assert_called_once_with("127.0.0.1", 11434, timeout=1200)
    assert connection.return_value.request.call_args.args[:2] == ("POST", "/api/chat")
    monkeypatch.setattr(llm, "HOST", "http://[::1]:8080")
    response.read.return_value = json.dumps(
        {"models": [{"name": llm.SMALL, "digest": "sample"}]}
    ).encode()
    assert llm.installed_digests() == {llm.SMALL: "sample"}
    connection.assert_called_with("::1", 8080, timeout=30)
    connection.return_value.request.assert_called_with("GET", "/api/tags")
    assert connection.return_value.close.call_count == 2


@pytest.mark.parametrize("status", [302, 307, 401, 500])
def test_http_errors_do_not_follow_redirects_or_reveal_body(local_server, status):
    connection, response = local_server
    response.status = status
    response.read.return_value = b"private"
    with pytest.raises(ConnectionError if status == 500 else SystemExit) as failure:
        llm.ollama_send({})
    assert "private" not in str(failure.value)
    response.read.assert_not_called()
    assert connection.return_value.request.call_count == 1
    connection.return_value.close.assert_called_once()


@pytest.mark.parametrize("payload", [b"bad", b"[]", b"{}", b'{"message":{"content":null}}'])
def test_bad_ollama_envelope(local_server, payload):
    _, response = local_server
    response.read.return_value = payload
    with pytest.raises(ConnectionError, match="invalid_reply"):
        llm.ollama_send({})


def test_large_reply_is_bounded(local_server, monkeypatch):
    _, response = local_server
    monkeypatch.setattr(llm, "MAX_RESPONSE_BYTES", 8)
    response.read.return_value = b"123456789"
    with pytest.raises(ConnectionError, match="oversized_reply"):
        llm.installed_digests()
    response.read.assert_called_once_with(9)


def test_score_rejects_duplicate_missing_or_unpaired_records():
    for records, results in [([REC], {}), ([REC, REC], {"T-1": {}}), ([REC], {"other": {}})]:
        with pytest.raises(ValueError, match="unique expense"):
            messy_eval.score(records, results, {"T-1": "Marketing"})


def reply(answer="Marketing", stop="stop", text=None):
    return {
        "text": text if text is not None else json.dumps({"bought": "x", "answer": answer}),
        "stop_reason": stop,
        "input_tokens": 900,
        "output_tokens": 20,
    }


def backend(tmp_path, send, model=llm.SMALL):
    return llm.OllamaBackend(model, tmp_path / "r.jsonl", send, sleep=lambda s: None)


def test_good_answer(tmp_path):
    out = backend(tmp_path, lambda q: reply()).classify(REC)
    assert (out["category"], out["unsure"], out["problem"]) == ("Marketing", False, None)


@pytest.mark.parametrize(
    "bad",
    [
        reply(stop="length"),
        reply(text="not json"),
        reply(text="[]"),
        reply("Groceries"),
        reply(text='{"bought": "x"}'),
        reply(text='{"answer": ["Marketing"]}'),
    ],
)
def test_bad_replies_go_to_a_person(tmp_path, bad):
    out = backend(tmp_path, lambda q: bad).classify(REC)
    assert out["category"] is None and out["unsure"] and out["problem"]


@pytest.mark.parametrize("answer", llm.ASK_A_PERSON)
def test_model_can_ask_for_a_person(tmp_path, answer):
    out = backend(tmp_path, lambda q: reply(answer)).classify(REC)
    assert (out["category"], out["unsure"], out["problem"]) == (None, True, None)


def test_stored_reply_is_replayed_without_a_call(tmp_path):
    backend(tmp_path, lambda q: reply()).classify(REC)
    assert backend(tmp_path, None).classify(REC)["category"] == "Marketing"


def test_no_stored_reply_and_not_live_is_an_error(tmp_path):
    with pytest.raises(LookupError):
        backend(tmp_path, None).classify(REC)


def test_failed_call_is_retried(tmp_path):
    seen = []

    def send(q):
        seen.append(1)
        if len(seen) == 1:
            raise ConnectionError("server_500")
        return reply()

    assert backend(tmp_path, send).classify(REC)["category"] == "Marketing"


def test_total_failure_goes_to_a_person_and_is_not_stored(tmp_path):
    def send(q):
        raise ConnectionError("no_reply")

    out = backend(tmp_path, send).classify(REC)
    assert out["category"] is None and out["unsure"]
    assert not (tmp_path / "r.jsonl").exists()


def test_only_unsure_records_reach_the_strong_model(tmp_path):
    asked = []

    def send(q):
        asked.append(q["model"])
        if q["model"] == llm.SMALL:
            return reply("Can't tell" if "vague" in q["messages"][1]["content"] else "Marketing")
        return reply("Meals & Catering")

    router = llm.UnsureRouter(backend(tmp_path, send), backend(tmp_path, send, llm.STRONG))
    assert router.classify(REC)["category"] == "Marketing"
    assert asked == [llm.SMALL]
    out = router.classify({**REC, "record_id": "T-2", "description": "vague"})
    assert out["category"] == "Meals & Catering" and len(out["tiers"]) == 2


def test_model_never_sees_labels_or_the_plain_english_help():
    records, labels = messy_eval.load("dev")
    plain = json.loads((messy_eval.DATA / "plain_english.json").read_text(encoding="utf-8"))
    for r in records:
        sent = json.loads(llm.build_request(llm.SMALL, r)["messages"][1]["content"])
        assert set(sent) == {
            "record_type",
            "vendor",
            "description",
            "amount",
            "currency",
            "department",
        }
        assert plain[r["record_id"]] not in json.dumps(sent, ensure_ascii=False)
    assert "Alex" not in llm.system_prompt()


def test_flagged_records_still_always_go_to_a_person(tmp_path):
    class Router:
        def classify(self, record):
            return {
                "category": "Meals & Catering",
                "confidence": 1.0,
                "tier": "x",
                "backend": "x",
                "cost_usd": 0,
                "latency_ms": 0,
                "difficulty_signals": [],
            }

    big = {
        **REC,
        "amount": 9999.0,
        "category_recorded": "Meals & Catering",
        "submitted_at": "2026-09-01T00:00:00+00:00",
        "receipt_attached": True,
    }
    assert process_batch([big], Router())[0]["decision"] == "approval_queue"


def test_whole_evaluation_runs_on_fake_replies(tmp_path):
    _, labels = messy_eval.load("final")
    records, _ = messy_eval.load("final")
    answer = {
        json.dumps(llm.visible_fields(r), ensure_ascii=False): labels[r["record_id"]]
        for r in records
    }

    def send(q):
        return reply(answer[q["messages"][1]["content"]])

    report = messy_eval.run("final", send, with_strong=True, out=tmp_path)
    s = report["setups"]["small_then_strong"]
    assert (
        s["accuracy"] == 1.0 and s["no_answer_records_sent_to_a_person"] == s["no_answer_records"]
    )
    assert s["missed_over_limit_flags"] == s["false_over_limit_flags"] == 0
    assert (
        messy_eval.run("final", None, with_strong=True, out=tmp_path)["setups"].keys()
        == report["setups"].keys()
    )


def test_final_run_is_frozen(tmp_path):
    path = tmp_path / "freeze.json"
    messy_eval.check_freeze({"a": "Marketing"}, path, create=True)
    messy_eval.check_freeze({"a": "Marketing"}, path, create=True)
    with pytest.raises(SystemExit):
        messy_eval.check_freeze({"a": "Meals & Catering"}, path, create=True)


def test_statistics_match_known_values():
    assert messy_eval.paired_p(0, 5) == pytest.approx(0.0625)
    assert messy_eval.paired_p(3, 3) == 1.0
    low, high = messy_eval.wilson(85, 100)
    assert (low, high) == pytest.approx((0.7672, 0.9069), abs=2e-3)


def test_labels_are_complete_and_allowed():
    data = json.loads((messy_eval.DATA / "labels.json").read_text(encoding="utf-8"))
    assert len(data["labels"]) == 300 and len(data["repeat_labels"]) == 30
    assert set(data["labels"].values()) <= set(CATEGORIES) | {"No good fit", "Can't tell"}
