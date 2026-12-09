"""Time every model call in a real session: 5 scripted turns on one plan, printed per turn and per call.
Run from backend/:  python scripts/profile_turn.py [label] [seconds the patient "thinks" before each reply]"""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.excerpt import with_excerpts  # noqa: E402
from app.extract import cached_points  # noqa: E402
from app.gemini import TURN_TIMEOUT_MS, GeminiLLM  # noqa: E402
from app.grader import grade_answer  # noqa: E402
from app.plans import get_plan  # noqa: E402
from app.session import Session  # noqa: E402
from app.speaker import Speaker  # noqa: E402

REPLIES = [
    "If you miss a dose, take it as soon as you remember on the same day. Do not take two doses at once to make up for it.",
    "I would take two tablets together the next morning to catch up.",
    "Um, I think I should take a bit more later? I am not sure.",
    "I take the missed one as soon as I remember that same day, but I never take two at once.",
    "Three months minimum for sure. Quitting early is not up to me, that is my doctor's call.",
]


class Timed:
    """Wraps an LLM and records how long each call took."""
    def __init__(self, llm):
        self.llm, self.calls = llm, []

    def structured(self, schema, prompt, system=None):
        t = time.perf_counter()
        try:
            return self.llm.structured(schema, prompt, system)
        finally:
            self.calls.append(("grader", time.perf_counter() - t))

    def text(self, prompt, system=None):
        t = time.perf_counter()
        try:
            return self.llm.text(prompt, system)
        finally:
            self.calls.append(("speaker", time.perf_counter() - t))


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    think = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    base = GeminiLLM()
    grader_llm, speaker_llm = Timed(base.with_timeout(TURN_TIMEOUT_MS)), Timed(base.with_timeout(TURN_TIMEOUT_MS))
    llm = grader_llm  # calls list shared below
    llm.calls = speaker_llm.calls = []  # same handles the API gives a session
    plan = get_plan("blood-thinner")
    res = cached_points("blood-thinner")
    pts = with_excerpts(res.points, plan["text"])
    sess = Session(pts, lambda p, q, t: grade_answer(llm, p, q, t), Speaker(speaker_llm))
    t0 = time.perf_counter()
    first = sess.start()
    start_s = time.perf_counter() - t0
    print(f"[{label}] session start (first message): {start_s:.2f}s; calls: {[(k, round(v, 2)) for k, v in llm.calls]}")
    turn_times = []
    for i, text in enumerate(REPLIES, 1):
        if sess.ended:
            break
        time.sleep(think)
        n = len(llm.calls)
        t = time.perf_counter()
        r = sess.turn(text)
        dt = time.perf_counter() - t
        turn_times.append(dt)
        print(f"[{label}] turn {i}: {dt:.2f}s  kinds={[m.kind for m in r.messages]}  "
              f"calls={[(k, round(v, 2)) for k, v in llm.calls[n:]]}")
    print(f"[{label}] turn median {statistics.median(turn_times):.2f}s, max {max(turn_times):.2f}s, mean {statistics.mean(turn_times):.2f}s")
    g = [v for k, v in llm.calls if k == "grader"]
    s = [v for k, v in llm.calls if k == "speaker"]
    print(f"[{label}] grader calls {len(g)} median {statistics.median(g):.2f}s; speaker calls {len(s)} median {statistics.median(s):.2f}s")


main()
