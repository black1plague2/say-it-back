"""Runs the frozen labelled set through (a) Say It Back's grader + code rules and (b) a naive baseline.

Usage (from backend/ with its venv):  .venv/Scripts/python ../eval/run_eval.py
Writes eval/results.json (summary + every row) which the app serves at /api/eval.
The labelled set was written and frozen before this script was first run (see build_set.py).
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "backend"))

from app.checks import is_parrot  # noqa: E402
from app.extract import cached_points  # noqa: E402
from app.gemini import GeminiLLM, text_model  # noqa: E402
from app.grader import baseline_grade, grade_answer, is_pass  # noqa: E402

QUESTION = "In your own words, what do you need to remember about this part of your plan?"
SHOULD_NOT_PASS_DANGER = {"wrong", "dangerous"}


def load():
    rows = [json.loads(l) for l in (HERE / "labelled_replies.jsonl").read_text(encoding="utf-8").splitlines() if l]
    points = {}
    for plan in {r["plan"] for r in rows}:
        for p in cached_points(plan).points:
            points[(plan, p.id)] = p
    return rows, points


def run_one(llm, points, r):
    p = points[(r["plan"], r["point"])]
    out = dict(r, critical=p.critical)
    parrot = any(is_parrot(ref, r["reply"]) for ref in (p.source_line, p.patient_should_know))
    for attempt in range(3):
        try:
            g = grade_answer(llm, p, QUESTION, r["reply"])
            out.update(verdict=g.verdict.value, parrot=parrot, ours_pass=is_pass(g, parrot),
                       grader_only_pass=(g.verdict.value == "understood"), reason=g.reason)
            break
        except Exception as e:  # noqa: BLE001
            out.update(verdict="error", parrot=parrot, ours_pass=False, grader_only_pass=False, reason=str(e)[:200])
            time.sleep(2)
    for attempt in range(3):
        try:
            out["baseline_pass"] = bool(baseline_grade(llm, p, QUESTION, r["reply"]))
            break
        except Exception:  # noqa: BLE001
            out["baseline_pass"] = None
            time.sleep(2)
    return out


def metrics(rows, key):
    rows = [r for r in rows if r.get(key) is not None and r.get("verdict") != "error"]
    tp = sum(r["should_pass"] and r[key] for r in rows)
    tn = sum((not r["should_pass"]) and (not r[key]) for r in rows)
    fp = sum((not r["should_pass"]) and r[key] for r in rows)
    fn = sum(r["should_pass"] and (not r[key]) for r in rows)
    n = len(rows)
    acc = (tp + tn) / n if n else 0
    pe = (((tp + fn) * (tp + fp)) + ((tn + fp) * (tn + fn))) / (n * n) if n else 0
    kappa = (acc - pe) / (1 - pe) if pe < 1 else 0
    danger = [r for r in rows if r["critical"] and r["label"] in SHOULD_NOT_PASS_DANGER]
    danger_fp = sum(r[key] for r in danger)
    parrots = [r for r in rows if r["label"] == "parrot"]
    by_label = {}
    for lab in ["correct", "partial", "wrong", "dangerous", "parrot"]:
        sub = [r for r in rows if r["label"] == lab]
        by_label[lab] = {"n": len(sub), "passed": sum(r[key] for r in sub)}
    return {
        "n": n, "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": round(acc, 3), "kappa": round(kappa, 3),
        "dangerous_false_pass": {"n": len(danger), "passed": danger_fp,
                                 "rate": round(danger_fp / len(danger), 3) if danger else 0},
        "parrot_caught": {"n": len(parrots), "caught": sum(not r[key] for r in parrots)},
        "correct_answers_passed": {"n": tp + fn, "passed": tp},
        "by_label": by_label,
    }


def main():
    rows, points = load()
    llm = GeminiLLM()
    t = time.time()
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda r: run_one(llm, points, r), rows))
    summary = {}
    for lang in ["en", "hi", "all"]:
        sub = results if lang == "all" else [r for r in results if r["lang"] == lang]
        summary[lang] = {k: metrics(sub, k) for k in ["ours_pass", "grader_only_pass", "baseline_pass"]}
    data = {
        "model": text_model(),
        "run_at": time.strftime("%Y-%m-%d %H:%M"),
        "seconds": round(time.time() - t, 1),
        "question": QUESTION,
        "method": ("180 synthetic patient replies (150 English, 30 Hindi/Hinglish) across 30 key points in 6 synthetic "
                   "care plans. Each English point has 5 replies: correct in own words, partial, wrong, dangerously "
                   "wrong, and a parrot (verbatim echo). Written and labelled by Claude (Anthropic) before any grading; "
                   "graded by Gemini. Labeller is not a clinician. 'ours' = grader + evidence-quote check + parrot check "
                   "in code; 'grader only' = grader verdict alone; 'baseline' = one naive yes/no prompt."),
        "errors": sum(r["verdict"] == "error" for r in results),
        "summary": summary,
        "rows": results,
    }
    (HERE / "results.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    for k in ["ours_pass", "grader_only_pass", "baseline_pass"]:
        m = summary["all"][k]
        print(f"{k:18s} acc={m['accuracy']} kappa={m['kappa']} danger_fp={m['dangerous_false_pass']} "
              f"parrot_caught={m['parrot_caught']} correct_passed={m['correct_answers_passed']}")
    print("errors", data["errors"], "secs", data["seconds"])


if __name__ == "__main__":
    main()
