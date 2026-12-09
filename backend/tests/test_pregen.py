"""Every point's explain / say-back lines are generated in parallel at session start."""
import threading
import time
import types

from app.gemini import GeminiLLM
from app.models import GradeOut
from app.session import Session
from app.speaker import Speaker, template
from tests.test_session import FakeGrader, G, kp


class CountingSpeaker:
    number_failures: list = []

    def __init__(self, slow_after_first=0.0, record=None):
        self.calls, self.slow, self.lock = [], slow_after_first, threading.Lock()
        self.live, self.peak = 0, 0

    def utter(self, kind, point, missing=None, previous="", **ctx):
        with self.lock:
            self.calls.append((kind, point.id, threading.current_thread().name))
            self.live += 1
            self.peak = max(self.peak, self.live)
        if point.id != "p1":
            time.sleep(self.slow)
        with self.lock:
            self.live -= 1
        return f"{kind} for {point.id}"


def test_all_points_are_prepared_at_start_so_advancing_needs_no_speaker_call():
    sp = CountingSpeaker()
    s = Session([kp(1), kp(2), kp(3)], FakeGrader(G("understood"), G("understood")), sp)
    r = s.start()
    assert [m.text for m in r.messages] == ["explain for p1", "say_back for p1"]
    deadline = time.time() + 2
    while len(sp.calls) < 6 and time.time() < deadline:
        time.sleep(0.01)
    assert sorted((k, p) for k, p, _ in sp.calls) == sorted((k, f"p{i}") for i in (1, 2, 3) for k in ("explain", "say_back"))
    n = len(sp.calls)
    r = s.turn("with breakfast daily")
    assert [m.text for m in r.messages] == ["explain for p2", "say_back for p2"]
    assert len(sp.calls) == n  # nothing new was generated to advance


def test_first_message_does_not_wait_for_the_other_points():
    sp = CountingSpeaker(slow_after_first=0.6)
    s = Session([kp(1), kp(2), kp(3)], FakeGrader(), sp)
    t = time.perf_counter()
    r = s.start()
    assert time.perf_counter() - t < 0.4 and r.messages[0].point_id == "p1"


def test_advancing_waits_for_a_point_still_being_written():
    sp = CountingSpeaker(slow_after_first=0.3)
    s = Session([kp(1), kp(2)], FakeGrader(G("understood")), sp)
    s.start()
    r = s.turn("with breakfast daily")
    assert [m.text for m in r.messages][-2:] == ["explain for p2", "say_back for p2"]


def test_at_most_six_calls_run_at_once():
    sp = CountingSpeaker(slow_after_first=0.15)
    s = Session([kp(i) for i in range(1, 7)], FakeGrader(), sp)
    s.start()
    time.sleep(0.6)
    assert sp.peak <= 6 and len(sp.calls) == 12


def test_pregenerated_lines_still_go_through_the_number_and_phrase_guards():
    class Bad:
        def text(self, prompt, system=None):
            return "Take 10 mg three times a day. You are cleared to stop."
    sp = Speaker(Bad())
    s = Session([kp(1), kp(2)], FakeGrader(G("understood")), sp)
    r = s.start()
    assert r.messages[0].text == template("explain", kp(1))
    r = s.turn("with breakfast daily")
    assert r.messages[-2].text == template("explain", kp(2)) and r.messages[-1].text == template("say_back", kp(2))
    assert sp.guard_failures


def test_critical_points_get_their_application_question_prepared_too():
    sp = CountingSpeaker()
    s = Session([kp(1, critical=True)], FakeGrader(G("understood")), sp)
    s.start()
    time.sleep(0.2)
    n = len(sp.calls)
    r = s.turn("with breakfast daily")
    assert r.messages[-1].kind == "apply" and len(sp.calls) == n


class _FakeModels:
    def __init__(self, errors=()):
        self.configs, self.errors = [], list(errors)

    def generate_content(self, model, contents, config):
        self.configs.append(config)
        if self.errors:
            raise self.errors.pop(0)
        return types.SimpleNamespace(text=" hi ", parsed=None)


def _patch_client(monkeypatch, models):
    from app import gemini
    monkeypatch.setattr(gemini, "get_client", lambda: types.SimpleNamespace(models=models))
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)


def test_per_call_timeout_is_sent_with_the_request(monkeypatch):
    m = _FakeModels()
    _patch_client(monkeypatch, m)
    assert GeminiLLM(timeout_ms=12_000).text("p") == "hi"
    assert m.configs[0].http_options.timeout == 12_000
    assert m.configs[0].thinking_config.thinking_level.name == "MINIMAL"


def test_zero_retries_gives_up_after_one_slow_call(monkeypatch):
    m = _FakeModels(errors=[TimeoutError("deadline exceeded")])
    _patch_client(monkeypatch, m)
    import pytest
    with pytest.raises(RuntimeError):
        GeminiLLM(retries=0, timeout_ms=12_000).text("p")
    assert len(m.configs) == 1


def test_other_errors_are_retried_once(monkeypatch):
    m = _FakeModels(errors=[ValueError("bad json")])
    _patch_client(monkeypatch, m)
    assert GeminiLLM().text("p") == "hi" and len(m.configs) == 2


def test_session_grader_and_speaker_use_the_short_timeout():
    from app import main
    fast = main._turn_llm(GeminiLLM())
    assert fast.timeout_ms == 12_000
    assert main._turn_llm(GeminiLLM(), retries=0).retries == 0
    other = object()
    assert main._turn_llm(other) is other  # test fakes pass through unchanged


def test_client_is_built_once_even_when_threads_ask_at_the_same_time(monkeypatch):
    import google.genai
    from app import gemini
    built = []
    monkeypatch.setattr(google.genai, "Client", lambda **kw: built.append(kw) or time.sleep(0.05) or object())
    monkeypatch.setattr(gemini, "_client", None)
    got = []
    ts = [threading.Thread(target=lambda: got.append(gemini.get_client())) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(built) == 1 and len({id(g) for g in got}) == 1


class _SlowThenFast:
    """First call hangs (like the 10 s DEADLINE_EXCEEDED hangs seen live); later calls are quick."""
    def __init__(self, hang=1.5):
        self.n, self.hang, self.lock = 0, hang, threading.Lock()

    def generate_content(self, model, contents, config):
        with self.lock:
            self.n += 1
            first = self.n == 1
        if first:
            threading.Event().wait(self.hang)  # time.sleep is patched out by _patch_client
        return types.SimpleNamespace(text=" ok ", parsed=None)


def test_a_hung_call_is_hedged_with_a_second_call_instead_of_waiting(monkeypatch):
    m = _SlowThenFast()
    _patch_client(monkeypatch, m)
    t = time.perf_counter()
    assert GeminiLLM(timeout_ms=12_000, hedge_s=0.1).text("p") == "ok"
    assert time.perf_counter() - t < 1.0 and m.n == 2


def test_a_quick_call_is_not_hedged(monkeypatch):
    m = _SlowThenFast(hang=0)
    _patch_client(monkeypatch, m)
    assert GeminiLLM(timeout_ms=12_000, hedge_s=0.5).text("p") == "ok" and m.n == 1


def test_session_models_hedge_after_four_seconds():
    from app import main
    assert main._turn_llm(GeminiLLM()).hedge_s == 4.0


def test_point_one_is_written_before_the_other_points_start():
    started = []

    class Sp:
        number_failures: list = []

        def utter(self, kind, point, missing=None, previous="", **ctx):
            started.append((time.perf_counter(), kind, point.id))
            if point.id == "p1":
                time.sleep(0.25)
            return f"{kind} for {point.id}"

    s = Session([kp(1), kp(2), kp(3)], FakeGrader(), Sp())
    s.start()
    time.sleep(0.3)
    first_other = min(t for t, _, pid in started if pid != "p1")
    p1_done = min(t for t, _, pid in started if pid == "p1") + 0.25
    assert first_other >= p1_done - 0.02  # the rest only start once the first message is ready


def test_startup_warm_up_makes_one_cheap_call_and_survives_failure(monkeypatch):
    from app import main
    calls = []

    class L:
        def text(self, prompt, system=None):
            calls.append(prompt)
            raise RuntimeError("down")

    monkeypatch.setattr(main, "get_llm", lambda: L())
    t = main.warm_up()
    t.join(2)
    assert len(calls) == 1 and not t.is_alive()
