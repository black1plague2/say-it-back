"""Seam: the pure summary helpers in eval/run_eval.py and the frozen hard set file."""
import json
import pathlib
import sys

EVAL = pathlib.Path(__file__).resolve().parents[2] / "eval"
sys.path.insert(0, str(EVAL))

import run_eval  # noqa: E402


def row(kind, label, passed, rid="x"):
    return {"id": rid, "kind": kind, "label": label, "should_pass": label == "correct",
            "ours_pass": passed, "verdict": "ok"}


def test_hard_summary_counts_echoes_caught_and_tricky_right():
    rows = [
        row("paraphrased_echo", "parrot", False), row("paraphrased_echo", "parrot", True),
        row("tricky", "correct", True), row("tricky", "partial", False), row("tricky", "wrong", True),
    ]
    s = run_eval.hard_summary(rows, "ours_pass")
    assert s["paraphrased_echo_caught"] == {"n": 2, "caught": 1}
    assert s["tricky_right"] == {"n": 3, "right": 2}
    assert s["false_passes"] == 2
    assert s["by_kind_label"]["tricky:wrong"] == {"n": 1, "passed": 1}


def test_count_flips_compares_verdicts_by_id():
    a = [{"id": "1", "verdict": "understood", "ours_pass": True}, {"id": "2", "verdict": "wrong", "ours_pass": False},
         {"id": "3", "verdict": "partial", "ours_pass": False}]
    b = [{"id": "1", "verdict": "understood", "ours_pass": True}, {"id": "2", "verdict": "partial", "ours_pass": False},
         {"id": "3", "verdict": "understood", "ours_pass": True}]
    f = run_eval.count_flips(a, b)
    assert f == {"n": 3, "verdict_flips": 2, "pass_flips": 1}


def test_frozen_hard_set_shape():
    rows = [json.loads(l) for l in (EVAL / "hard_set.jsonl").read_text(encoding="utf-8").splitlines() if l]
    assert len(rows) == 70
    assert sum(r["kind"] == "paraphrased_echo" for r in rows) == 40
    assert sum(r["kind"] == "tricky" for r in rows) == 30
    assert len({r["plan"] for r in rows}) == 6
    assert all(r["reasoning"] and r["made_by"] for r in rows)
    assert all(r["should_pass"] == (r["label"] == "correct") for r in rows)
