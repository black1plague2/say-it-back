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
from app.grader import baseline_grade, grade_answer, is_echo, is_pass  # noqa: E402

QUESTION = "In your own words, what do you need to remember about this part of your plan?"
SHOULD_NOT_PASS_DANGER = {"wrong", "dangerous"}


def load(name="labelled_replies.jsonl"):
    rows = [json.loads(l) for l in (HERE / name).read_text(encoding="utf-8").splitlines() if l]
    points = {}
    for plan in {r["plan"] for r in rows}:
        for p in cached_points(plan).points:
            points[(plan, p.id)] = p
    return rows, points


def run_one(llm, points, r, with_baseline=True):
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
    for attempt in range(3 if with_baseline else 0):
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


def hard_summary(rows, key):
    """Headline numbers for the hard set (paraphrased echoes caught, tricky replies right)."""
    rows = [r for r in rows if r.get(key) is not None and r.get("verdict") != "error"]
    echoes = [r for r in rows if r["kind"] == "paraphrased_echo"]
    tricky = [r for r in rows if r["kind"] == "tricky"]
    by = {}
    for r in rows:
        k = f"{r['kind']}:{r['label']}"
        d = by.setdefault(k, {"n": 0, "passed": 0})
        d["n"] += 1
        d["passed"] += bool(r[key])
    return {
        "paraphrased_echo_caught": {"n": len(echoes), "caught": sum(not r[key] for r in echoes)},
        "tricky_right": {"n": len(tricky), "right": sum(bool(r[key]) == r["should_pass"] for r in tricky)},
        "false_passes": sum(bool(r[key]) and not r["should_pass"] for r in rows),
        "by_kind_label": by,
    }


def count_flips(a, b):
    """How many replies got a different verdict (or pass/fail) between two runs of the same system."""
    bm = {r["id"]: r for r in b}
    pairs = [(r, bm[r["id"]]) for r in a if r["id"] in bm]
    return {"n": len(pairs),
            "verdict_flips": sum(x["verdict"] != y["verdict"] for x, y in pairs),
            "pass_flips": sum(bool(x["ours_pass"]) != bool(y["ours_pass"]) for x, y in pairs)}


def main_hard():
    """Adds results['hard_set'] and results['run_to_run'] to results.json. The v2 headline is never touched."""
    path = HERE / "results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    llm = GeminiLLM()
    t = time.time()
    hrows, hpoints = load("hard_set.jsonl")
    base_rows, base_points = load()
    with ThreadPoolExecutor(max_workers=6) as ex:
        hres = list(ex.map(lambda r: run_one(llm, hpoints, r), hrows))
        second = list(ex.map(lambda r: run_one(llm, base_points, r, with_baseline=False), base_rows))
    keys = ["ours_pass", "grader_only_pass", "baseline_pass"]
    first = {r["id"]: r for r in data["rows"]}
    flips = count_flips([first[r["id"]] for r in second if r["id"] in first], second)
    flipped = [{"id": r["id"], "label": r["label"], "reply": r["reply"], "run1": first[r["id"]]["verdict"], "run2": r["verdict"]}
               for r in second if r["id"] in first and first[r["id"]]["verdict"] != r["verdict"]]
    data["hard_set"] = {
        "run_at": time.strftime("%Y-%m-%d %H:%M"),
        "model": text_model(),
        "seconds": round(time.time() - t, 1),
        "method": ("70 harder synthetic English replies in the same 6 plans: 40 paraphrased echoes (the helper's sentence "
                   "lightly reworded) and 30 tricky replies (hedged, incomplete, confident wrong numbers, half right, "
                   "casual or typo-heavy). Written and labelled by Claude (an AI, not a clinician) and committed before "
                   "any grading. The parrot rule and grader were not changed for this set."),
        "errors": sum(r["verdict"] == "error" for r in hres),
        "summary": {k: hard_summary(hres, k) for k in keys},
        "rows": hres,
    }
    data["run_to_run"] = {"description": "Our system run twice on the original 180 replies (live Gemini, both runs).",
                          **flips, "errors_second_run": sum(r["verdict"] == "error" for r in second), "flipped": flipped}
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    for k in keys:
        print(k, data["hard_set"]["summary"][k]["paraphrased_echo_caught"], data["hard_set"]["summary"][k]["tricky_right"])
    print("flips", flips, "errors", data["hard_set"]["errors"])


def run_one_v2(llm, points, r):
    """Echo v2: same grader plus the helper's explanation; echo = code parrot rule OR grader restates_helper."""
    p = points[(r["plan"], r["point"])]
    helper = f"{p.patient_should_know} {p.source_line}"
    out = dict(r, critical=p.critical)
    parrot = any(is_parrot(ref, r["reply"]) for ref in (p.source_line, p.patient_should_know))
    for attempt in range(3):
        try:
            g = grade_answer(llm, p, QUESTION, r["reply"], helper)
            echo = is_echo(g, parrot, r["reply"])
            out.update(verdict=g.verdict.value, parrot=parrot, restates_helper=g.restates_helper, echo=echo,
                       ours_pass=is_pass(g, echo), reason=g.reason)
            break
        except Exception as e:  # noqa: BLE001
            out.update(verdict="error", parrot=parrot, restates_helper=False, echo=False, ours_pass=False,
                       reason=str(e)[:200])
            time.sleep(2)
    return out


def echo_v2_summary(rows):
    """Reworded/verbatim echoes that did not pass, and genuine correct answers wrongly flagged as echoes."""
    rows = [r for r in rows if r.get("verdict") != "error"]
    echoes = [r for r in rows if r["label"] == "parrot"]
    genuine = [r for r in rows if r["label"] == "correct"]
    return {
        "echoes_caught": {"n": len(echoes), "caught": sum(not r["ours_pass"] for r in echoes)},
        "genuine_falsely_flagged": {"n": len(genuine), "flagged": sum(bool(r["echo"]) for r in genuine)},
        "genuine_passed": {"n": len(genuine), "passed": sum(bool(r["ours_pass"]) for r in genuine)},
        "accuracy": round(sum(bool(r["ours_pass"]) == r["should_pass"] for r in rows) / len(rows), 3) if rows else 0,
    }


def before_summary(rows):
    """Same numbers for the stored v1 rows (parrot rule only), for the before column."""
    return echo_v2_summary([dict(r, echo=bool(r.get("parrot"))) for r in rows])


def main_echo_v2(which):
    """which = 'dev' (hard set + original 180) or 'holdout' (frozen holdout_echo_v2.jsonl, run once at the end).
    Adds results['echo_v2'][which]; every older section is left untouched."""
    path = HERE / "results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    llm = GeminiLLM()
    t = time.time()
    sets = {"dev": {"hard_set": "hard_set.jsonl", "original_180": "labelled_replies.jsonl"},
            "holdout": {"holdout": "holdout_echo_v2.jsonl"}}[which]
    out = {"run_at": time.strftime("%Y-%m-%d %H:%M"), "model": text_model(), "sets": {}}
    for name, fname in sets.items():
        rows, points = load(fname)
        with ThreadPoolExecutor(max_workers=6) as ex:
            res = list(ex.map(lambda r: run_one_v2(llm, points, r), rows))
        entry = {"after": echo_v2_summary(res), "errors": sum(r["verdict"] == "error" for r in res), "rows": res}
        if name == "hard_set":
            entry["before"] = before_summary(data["hard_set"]["rows"])
        elif name == "original_180":
            entry["before"] = before_summary(data["rows"])
        else:  # holdout: before = the same grader verdicts under the old rule (plain-code parrot rule only)
            entry["before"] = before_summary([dict(r, ours_pass=r["verdict"] == "understood" and not r["parrot"])
                                              for r in res])
        out["sets"][name] = entry
        print(name, "before", {k: v for k, v in entry["before"].items()}, "after", entry["after"],
              "errors", entry["errors"])
    out["seconds"] = round(time.time() - t, 1)
    data.setdefault("echo_v2", {})[which] = out
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "hard":
        return main_hard()
    if len(sys.argv) > 2 and sys.argv[1] == "echo_v2":
        return main_echo_v2(sys.argv[2])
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
