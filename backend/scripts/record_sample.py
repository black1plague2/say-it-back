"""Record the sample session by running the real loop against the real model with scripted patient replies.
Run from backend/:  python scripts/record_sample.py"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.excerpt import with_excerpts  # noqa: E402
from app.extract import cached_points  # noqa: E402
from app.gemini import GeminiLLM, text_model  # noqa: E402
from app.grader import grade_answer  # noqa: E402
from app.plans import get_plan  # noqa: E402
from app.report import build_report  # noqa: E402
from app.session import Session  # noqa: E402
from app.speaker import Speaker  # noqa: E402

PLAN_ID = "blood-thinner"
# Scripted replies in order for each point id (patient replies are scripted in advance, so the model never writes them).
SCRIPT = {
    "p1": [
        "If you miss a dose, take it as soon as you remember on the same day. Do not take two doses at once to make up for it.",
        "I would take two tablets together the next morning to catch up.",
        "Um, I think I should take a bit more later? I am not sure.",
        "I take the missed one as soon as I remember that same day, but I never take two at once.",
    ],
    "p2": [
        "Three months minimum for sure. Quitting early is not up to me, that is my doctor's call.",
        "I would keep taking it for the full three months at least, and phone my doctor before I stop, even if my leg feels fine.",
    ],
    "p3": [
        "For a headache I can just take aspirin, it is a normal pill.",
        "Maybe ibuprofen is okay because it is different from aspirin?",
        "I still think a normal painkiller is fine.",
    ],
    "p4": [
        "Anything scary like heavy bleeding that will not stop, black poo, throwing up what looks like coffee, a sudden awful headache, a knock on the head, chest pain or struggling to breathe, and I phone 911 at once.",
        "I would call 911 straight away and not wait to see if it passes.",
    ],
    "p5": [
        "I have a visit on 14 March at 10 in the morning and I bring my medicine bottles.",
        "It is at the blood clinic with Nurse Okafor on 14 March at 10 am, and I bring all my medicine bottles.",
        "I would ring the clinic and ask, and I would not just skip the visit.",
    ],
}

llm = GeminiLLM()
plan = get_plan(PLAN_ID)
res = cached_points(PLAN_ID)
res.points = with_excerpts(res.points, plan["text"])
speaker = Speaker(llm)
sess = Session(res.points, lambda p, q, t: grade_answer(llm, p, q, t), speaker)
first = sess.start()
print(first.model_dump()["messages"])
used = {k: 0 for k in SCRIPT}
while not sess.ended:
    pid = sess.cur.point.id
    i = used[pid]
    if i >= len(SCRIPT[pid]):
        print("SCRIPT EXHAUSTED for", pid); break
    used[pid] += 1
    text = SCRIPT[pid][i]
    r = sess.turn(text)
    print(f"[{pid}] PATIENT: {text}\n   verdict={sess.transcript[[k for k,t in enumerate(sess.transcript) if t['role']=='patient'][-1]].get('verdict')}")
    for m in r.messages:
        print(f"   {m.kind.upper()}: {m.text}")
rep = build_report(sess, plan["title"])
print({p["id"]: p["level"] for p in rep["points"]}, "number_failures:", speaker.number_failures)
out = {
    "plan_id": PLAN_ID, "plan_title": plan["title"], "model": text_model(),
    "recorded": time.strftime("%Y-%m-%d"),
    "note": "Real session loop and real model. Patient replies were scripted in advance. SYNTHETIC - NOT REAL PATIENT DATA.",
    "points": [p.model_dump() for p in res.points],
    "transcript": sess.transcript, "report": rep,
}
Path(__file__).resolve().parents[1].joinpath("app/fixtures/sample_session.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
