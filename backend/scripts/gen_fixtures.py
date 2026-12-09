"""One-off: run real extraction on the 6 built-in plans and save JSON fixtures. Run from backend/."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.extract import FIXTURES, extract_points  # noqa: E402
from app.gemini import GeminiLLM  # noqa: E402
from app.plans import get_plan, plan_ids  # noqa: E402

llm = GeminiLLM()
for pid in plan_ids():
    res = extract_points(llm, get_plan(pid)["text"])
    (FIXTURES / f"extract_{pid}.json").write_text(res.model_dump_json(indent=2), encoding="utf-8")
    print(pid, len(res.points), "points;", len(res.dropped), "dropped;", res.warnings)
    for p in res.points:
        print("   ", p.kind, p.critical, "|", p.title, "|", p.source_line[:70])
