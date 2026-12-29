"""Replay the portfolio's frozen evaluation from the checked-in model replies."""

import json

from spendops import messy_eval


def test_final_replay_matches_published_results():
    assert (messy_eval.OUT / "freeze.json").is_file()
    published = json.loads((messy_eval.OUT / "final.json").read_text(encoding="utf-8"))
    replay = messy_eval.run("final")

    # The rules run afresh on this machine. Model timings come from the saved replies.
    for report in (published, replay):
        del report["setups"]["rules"]["avg_latency_ms"]
    assert replay == published

    rules = replay["setups"]["rules"]
    model = replay["setups"]["small_model"]
    assert replay["records"] == 240
    assert rules["answerable"] == model["answerable"] == 204
    assert (rules["correct"], model["correct"]) == (65, 168)
    assert (model["no_answer_records"], model["no_answer_records_sent_to_a_person"]) == (36, 22)
