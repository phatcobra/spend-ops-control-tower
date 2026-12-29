"""The messy test set is well formed and carries no answer to leak."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORDS = [
    json.loads(line)
    for line in (ROOT / "data/messy/records.jsonl").read_text(encoding="utf-8").splitlines()
]
SPLIT = json.loads((ROOT / "data/messy/split.json").read_text(encoding="utf-8"))


def test_300_unique_records():
    assert len({r["record_id"] for r in RECORDS}) == 300 == len(RECORDS)
    assert len({(r["vendor"], r["description"], r["amount"]) for r in RECORDS}) == 300


def test_no_category_is_stored():
    allowed = {
        "record_id",
        "record_type",
        "vendor",
        "description",
        "amount",
        "currency",
        "category_recorded",
        "submitted_at",
        "department",
        "submitter",
        "receipt_attached",
        "invoice_number",
    }
    for r in RECORDS:
        assert set(r) == allowed
        assert r["category_recorded"] is None
        assert r["amount"] > 0


def test_split_is_60_240_and_disjoint():
    dev, final = set(SPLIT["dev"]), set(SPLIT["final"])
    assert (len(dev), len(final)) == (60, 240)
    assert not dev & final
    assert dev | final == {r["record_id"] for r in RECORDS}
    assert len(set(SPLIT["repeat_labels"])) == 30


def test_labeling_page_matches_the_records():
    page = (ROOT / "docs/labeling/index.html").read_text(encoding="utf-8")
    line = next(x for x in page.splitlines() if x.startswith("const ITEMS="))
    items, _ = json.JSONDecoder().raw_decode(line[len("const ITEMS=") :])
    assert [(i[0], i[1], i[2], i[3]) for i in items] == [
        (r["record_id"], r["vendor"], r["description"], r["amount"]) for r in RECORDS
    ]


def test_every_record_has_a_plain_english_line_for_the_labeler():
    plain = json.loads((ROOT / "data/messy/plain_english.json").read_text(encoding="utf-8"))
    assert set(plain) == {r["record_id"] for r in RECORDS}
    assert all(v.strip() for v in plain.values())
