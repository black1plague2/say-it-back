"""The teaching loop as a state machine in code. UI-agnostic: typed or voice front ends call turn()."""
from __future__ import annotations

import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Literal

from pydantic import BaseModel

from .checks import is_parrot
from .grader import is_echo, is_pass
from .models import GradeOut, KeyPoint, Level, Verdict
from .safety import EMERGENCY_MESSAGE, OFF_PLAN_MESSAGE, emergency_phrase

MsgKind = Literal["explain", "say_back", "apply", "cue", "reteach", "info", "emergency", "off_plan", "closing"]
CLOSING = ("That was the last point. Thank you for going through your plan with me. "
           "Your care team will look at how it went and talk with you about anything that is still unclear.")
NOT_YET = "That is okay. This one needs a little more help, so I will mark it for your care team to go over with you."
MAX_TURNS = 60  # a session ends politely after this many answers, so one session cannot run forever
TURN_LIMIT_MESSAGE = ("We have talked for a long time, so I will stop here. "
                      "Your care team will look at how it went and talk with you about anything that is still unclear.")
PREGEN_WORKERS = 6
PREGEN_WAIT = 20.0  # seconds to wait for a prepared line before writing it live
PARROT_NOTE = "That sounds a lot like what I said. Let us try it a different way."


class AgentMessage(BaseModel):
    id: str = ""  # per-session message id; the voice endpoint speaks text only by this id
    text: str
    kind: MsgKind
    point_id: str | None = None
    source_line: str | None = None
    source_excerpt: str | None = None


class PointStatus(BaseModel):
    id: str
    title: str
    kind: str
    critical: bool
    state: Literal["pending", "active", "done"]
    level: Level | None = None
    stage: Literal["say_back", "apply"] | None = None


class TurnResult(BaseModel):
    messages: list[AgentMessage]
    statuses: list[PointStatus]
    done: bool
    emergency: bool = False


@dataclass
class Attempt:
    task: str
    text: str
    verdict: str
    evidence_quote: str
    missing: list[str]
    parrot: bool
    passed: bool


@dataclass
class PointState:
    point: KeyPoint
    stage: str = "say_back"  # say_back | apply
    cue_used: bool = False
    reteach_used: bool = False
    parroted: bool = False
    finished: bool = False
    level: Level | None = None
    attempts: list[Attempt] = field(default_factory=list)


GradeFn = Callable[..., GradeOut]  # (point, question, patient_text, helper_text) -> GradeOut


class Session:
    def __init__(self, points: list[KeyPoint], grade_fn: GradeFn, speaker):
        if not points:
            raise ValueError("A session needs at least one key point.")
        self._states = [PointState(p) for p in points]
        self._grade = grade_fn
        self._speaker = speaker
        self.idx = 0
        self.ended = False
        self.emergency = False
        self.open_questions: list[str] = []
        self.transcript: list[dict] = []
        self.created = time.time()
        self.touched = time.time()
        self.turns = 0
        self._task_question = ""
        self._last_teach = ""
        self._prep: dict[tuple[int, str], Future] = {}  # (point index, kind) -> line being written ahead of time
        self._out: list[AgentMessage] = []
        self.spoken: dict[str, str] = {}  # message id -> text the session itself produced (the only text TTS may speak)
        self.lock = threading.Lock()  # held by the API around each turn so turns never interleave

    # ------------------------------------------------------------ helpers
    @property
    def cur(self) -> PointState:
        return self._states[self.idx]

    def _say(self, text: str, kind: MsgKind, point: KeyPoint | None = None, source: bool = False):
        m = AgentMessage(id=f"m{len(self.spoken)}", text=text, kind=kind, point_id=point.id if point else None,
                         source_line=point.source_line if point and source else None,
                         source_excerpt=point.source_excerpt if point and source else None)
        self._out.append(m)
        self.spoken[m.id] = text
        self.transcript.append({"role": "agent", "kind": kind, "point_id": m.point_id, "text": text,
                                "source_line": m.source_line, "source_excerpt": m.source_excerpt})

    def statuses(self) -> list[PointStatus]:
        out = []
        for i, s in enumerate(self._states):
            state = "done" if s.finished else ("active" if i == self.idx and not self.ended else "pending")
            out.append(PointStatus(id=s.point.id, title=s.point.title, kind=s.point.kind, critical=s.point.critical,
                                   state=state, level=s.level,
                                   stage=s.stage if state == "active" else None))  # type: ignore[arg-type]
        return out

    def _result(self) -> TurnResult:
        msgs, self._out = self._out, []
        return TurnResult(messages=msgs, statuses=self.statuses(), done=self.ended, emergency=self.emergency)

    def _teach(self, kind: str, missing=None, patient_text: str = "", verdict: str = "") -> str:
        text = self._speaker.utter(kind, self.cur.point, missing, self._last_teach,
                                   question=self._task_question, patient_text=patient_text, verdict=verdict)
        self._last_teach = text
        return text

    def _submit(self, pool: ThreadPoolExecutor, idx: int, kinds: tuple[str, ...]):
        for kind in kinds:
            self._prep[(idx, kind)] = pool.submit(self._speaker.utter, kind, self._states[idx].point)

    def _later_kinds(self, idx: int) -> tuple[str, ...]:
        return ("apply",) if self._states[idx].point.critical else ()

    def _start_with_preparation(self):
        """Write every point's explain / say-back (and, for critical points, application) line in parallel.
        Point 1's two lines go first and alone, so the first message is as quick as one model call; the rest
        are written while the patient reads and answers. The speaker applies the number check and the phrase
        guard to each line, so prepared lines are checked like live ones."""
        pool = ThreadPoolExecutor(max_workers=PREGEN_WORKERS, thread_name_prefix="pregen")
        try:
            self._submit(pool, 0, ("explain", "say_back"))
            self._begin_point()  # waits only for point 1's two lines
            self._submit(pool, 0, self._later_kinds(0))
            for i in range(1, len(self._states)):
                self._submit(pool, i, ("explain", "say_back", *self._later_kinds(i)))
        finally:
            pool.shutdown(wait=False)  # queued lines still run; the threads end when the queue is empty

    def _prepared(self, kind: str) -> str | None:
        fut = self._prep.pop((self.idx, kind), None)
        if fut is None:
            return None
        try:
            return fut.result(timeout=PREGEN_WAIT)
        except Exception:
            return None

    def _begin_point(self):
        p = self.cur.point
        text = self._prepared("explain")
        if text is None:
            text = self._teach("explain")
        self._last_teach = text
        self._say(text, "explain", p, source=True)
        self._ask("say_back")

    def _ask(self, kind: str):
        q = self._prepared(kind)
        if q is None:
            q = self._speaker.utter(kind, self.cur.point, None, self._last_teach)
        self._task_question = q
        self._say(q, kind, self.cur.point)  # type: ignore[arg-type]

    def _finish_point(self, level: Level):
        st = self.cur
        st.finished, st.level, st.stage = True, level, "say_back"
        if self.idx + 1 < len(self._states):
            self.idx += 1
            self._begin_point()
        else:
            self.ended = True
            self._say(CLOSING, "closing")

    def _level(self) -> Level:
        st = self.cur
        if st.reteach_used:
            return "after_reteach"
        return "after_cue" if st.cue_used or st.parroted else "unprompted"  # an echoed say-back counts like a hint

    def _stop_emergency(self):
        self.ended = self.emergency = True
        self._say(EMERGENCY_MESSAGE, "emergency")

    # --------------------------------------------------------------- API
    def start(self) -> TurnResult:
        self._start_with_preparation()
        return self._result()

    def turn(self, text: str) -> TurnResult:
        self.touched = time.time()
        if self.ended:
            return self._result()
        self.turns += 1
        if self.turns > MAX_TURNS:
            self.ended = True
            self._say(TURN_LIMIT_MESSAGE, "closing")
            return self._result()
        text = text.strip()
        if not text:  # nothing said: ask again, no attempt, no cue
            self._say(self._task_question, self.cur.stage, self.cur.point)  # type: ignore[arg-type]
            return self._result()
        self.transcript.append({"role": "patient", "point_id": self.cur.point.id, "text": text})

        if emergency_phrase(text):
            self._stop_emergency()
            return self._result()

        st = self.cur
        task = st.stage
        try:
            grade = self._grade(st.point, self._task_question, text, self._last_teach)
        except Exception:
            grade = GradeOut(verdict=Verdict.unsure, evidence_quote="", reason="Grader unavailable.")

        if grade.emergency_now:
            self._stop_emergency()
            return self._result()

        if grade.off_plan_question:
            self.open_questions.append(text)
            self._say(OFF_PLAN_MESSAGE, "off_plan", st.point)
            self._say(self._task_question, task, st.point)  # type: ignore[arg-type]
            return self._result()

        parrot = False
        if task == "say_back":
            refs = [self._last_teach, st.point.source_line]
            parrot = is_echo(grade, any(is_parrot(r, text) for r in refs if r), text)
        passed = is_pass(grade, parrot)
        self.transcript[-1].update(verdict=grade.verdict.value, parrot=parrot, passed=passed,
                                   evidence_quote=grade.evidence_quote, missing=list(grade.missing))
        st.attempts.append(Attempt(task, text, grade.verdict.value, grade.evidence_quote, list(grade.missing),
                                   parrot, passed))

        if passed:
            if task == "say_back" and st.point.critical:
                st.stage = "apply"
                self._ask("apply")
            else:
                self._finish_point(self._level())
            return self._result()

        if parrot and grade.verdict == Verdict.understood and task == "say_back" and not st.parroted:
            st.parroted = True
            st.stage = "apply"
            self._say(PARROT_NOTE, "info", st.point)
            self._ask("apply")
            return self._result()

        if not st.cue_used:
            st.cue_used = True
            self._say(self._teach("cue", grade.missing, text, grade.verdict.value), "cue", st.point)
        elif not st.reteach_used:
            st.reteach_used = True
            self._say(self._teach("reteach", grade.missing, text, grade.verdict.value), "reteach", st.point)
        else:
            self._say(NOT_YET, "info", st.point)
            self._finish_point("not_yet")
        return self._result()
