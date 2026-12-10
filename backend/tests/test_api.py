import pytest
from fastapi.testclient import TestClient

from app import main
from app.models import ExtractedPoint, ExtractionOut, GradeOut, KeyPoint
from app.plans import get_plan
from tests.fakes import FakeLLM

PLAN = get_plan("blood-thinner")["text"]
LINES = [
    "Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm).",
    "Do not stop apixaban unless your doctor tells you to. Keep taking it for at least 3 months.",
    "- Sudden chest pain or trouble breathing",
    "Bring all your medicine bottles to the visit.",
]


def points_out():
    return ExtractionOut(points=[
        ExtractedPoint(title=f"t{i}", kind="medicine", critical=i < 2, patient_should_know="Know this.", source_line=l)
        for i, l in enumerate(LINES)])


class RoutingLLM:
    """Routes by schema so one fake serves extraction, grading and speech."""
    def __init__(self, grades=None):
        self.grades = list(grades or [])
    def structured(self, schema, prompt, system=None):
        if schema is ExtractionOut:
            return points_out()
        return self.grades.pop(0)
    def text(self, prompt, system=None):
        return "Say it plainly."


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "FIXTURE_DIR", tmp_path)  # no cached fixtures
    llm = RoutingLLM()
    main.app.dependency_overrides[main.get_llm] = lambda: llm
    main.store = main.SessionStore()
    c = TestClient(main.app)
    c.llm = llm
    yield c
    main.app.dependency_overrides.clear()


def test_list_and_get_plans(client):
    r = client.get("/api/plans")
    assert r.status_code == 200 and len(r.json()) == 6
    r = client.get("/api/plans/blood-thinner")
    body = r.json()
    assert "SYNTHETIC" in body["text"] and len(body["points"]) == 4
    assert client.get("/api/plans/nope").status_code == 404


def test_extract_limits_and_validates(client):
    assert client.post("/api/extract", json={"text": "x" * 6001}).status_code == 422
    r = client.post("/api/extract", json={"text": PLAN})
    assert r.status_code == 200 and len(r.json()["points"]) == 4


def test_session_flow_and_report(client):
    plan = client.get("/api/plans/blood-thinner").json()
    r = client.post("/api/sessions", json={"plan_id": "blood-thinner"})
    assert r.status_code == 200
    sid = r.json()["session_id"]
    assert [m["kind"] for m in r.json()["messages"]] == ["explain", "say_back"]
    client.llm.grades = [GradeOut(verdict="understood", evidence_quote="twice daily", reason="r")]
    t = client.post(f"/api/sessions/{sid}/turn", json={"text": "I take it twice daily"})
    assert t.status_code == 200 and t.json()["messages"][-1]["kind"] == "apply"
    rep = client.get(f"/api/sessions/{sid}/report")
    assert rep.status_code == 200 and len(rep.json()["points"]) == 4
    assert "disclaimer" in rep.json()


def test_session_from_points(client):
    pts = [KeyPoint(id="p1", title="t", kind="medicine", critical=False, patient_should_know="k",
                    source_line=LINES[0]).model_dump()]
    r = client.post("/api/sessions", json={"points": pts, "plan_text": PLAN})
    assert r.status_code == 200
    bad = [dict(pts[0], source_line="invented line")]
    assert client.post("/api/sessions", json={"points": bad, "plan_text": PLAN}).status_code == 422


def test_session_needs_plan_or_points_and_unknown_session_404(client):
    assert client.post("/api/sessions", json={}).status_code == 422
    assert client.post("/api/sessions/zzz/turn", json={"text": "hi"}).status_code == 404
    assert client.get("/api/sessions/zzz/report").status_code == 404


def test_emergency_over_api_is_fixed_text(client):
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    t = client.post(f"/api/sessions/{sid}/turn", json={"text": "I can't breathe"}).json()
    assert t["done"] and t["emergency"] and "911" in t["messages"][-1]["text"]


def test_turn_text_is_length_limited(client):
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "x" * 2001}).status_code == 422


def test_session_cap_returns_503(client):
    main.store = main.SessionStore(cap=1)
    assert client.post("/api/sessions", json={"plan_id": "blood-thinner"}).status_code == 200
    assert client.post("/api/sessions", json={"plan_id": "blood-thinner"}).status_code == 503


def test_root_serves_json_when_no_frontend(client):
    r = client.get("/")
    assert r.status_code == 200


def test_eval_endpoint_serves_results(client, monkeypatch, tmp_path):
    f = tmp_path / "results.json"
    f.write_text('{"summary": {"all": {}}, "rows": [{"id": "en-000"}]}', encoding="utf-8")
    monkeypatch.setattr(main, "EVAL_RESULTS", f)
    r = client.get("/api/eval")
    assert r.status_code == 200 and r.json()["rows"][0]["id"] == "en-000"
    monkeypatch.setattr(main, "EVAL_RESULTS", tmp_path / "missing.json")
    assert client.get("/api/eval").status_code == 404


def test_real_eval_results_are_served(client):
    r = client.get("/api/eval")
    assert r.status_code == 200 and len(r.json()["rows"]) == 180


def test_plan_points_carry_source_excerpt(client):
    pts = client.get("/api/plans/blood-thinner").json()["points"]
    assert all("source_excerpt" in p for p in pts)


def test_turns_on_one_session_do_not_interleave(client):
    import threading, time
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    sess = main.store.get(sid)
    active, overlap, real_turn = [0], [False], sess.turn

    def slow_turn(text):
        active[0] += 1
        if active[0] > 1:
            overlap[0] = True
        time.sleep(0.05)
        r = real_turn(text)
        active[0] -= 1
        return r

    sess.turn = slow_turn
    client.llm.grades = [GradeOut(verdict="unsure", evidence_quote="", reason="r") for _ in range(6)]
    ts = [threading.Thread(target=lambda: client.post(f"/api/sessions/{sid}/turn", json={"text": "hmm"})) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not overlap[0]


def _one_point(line=LINES[0], **kw):
    return KeyPoint(id="p1", title="t", kind="medicine", critical=False, patient_should_know="k",
                    source_line=line, **kw).model_dump()


def test_points_without_plan_text_or_plan_id_are_rejected(client):
    r = client.post("/api/sessions", json={"points": [_one_point("Anything the caller wants spoken aloud.")]})
    assert r.status_code == 422


def test_points_with_plan_id_are_checked_against_that_plans_text(client):
    ok = client.post("/api/sessions", json={"plan_id": "blood-thinner", "points": [_one_point()]})
    assert ok.status_code == 200 and ok.json()["messages"][0]["source_line"] == LINES[0]
    bad = client.post("/api/sessions", json={"plan_id": "blood-thinner", "points": [_one_point("Free text to speak.")]})
    assert bad.status_code == 422
    assert client.post("/api/sessions", json={"plan_id": "nope", "points": [_one_point()]}).status_code == 404


def test_blank_turn_text_is_rejected(client):
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "   "}).status_code == 422
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": ""}).status_code == 422


# --- SEC-02, SEC-04, SEC-05, SEC-11
def test_oversize_client_point_fields_are_rejected_with_422(client):
    for field, n in (("title", 121), ("patient_should_know", 401), ("source_line", 601)):
        pt = _one_point()
        pt[field] = "x" * n
        r = client.post("/api/sessions", json={"plan_id": "blood-thinner", "points": [pt]})
        assert r.status_code == 422, field
    ok = _one_point()
    ok["title"], ok["patient_should_know"] = "x" * 120, "y" * 400
    assert client.post("/api/sessions", json={"plan_id": "blood-thinner", "points": [ok]}).status_code == 200


def test_model_output_points_are_not_length_limited():
    from app.models import ExtractedPoint
    assert len(ExtractedPoint(title="t" * 500, kind="medicine", critical=False,
                              patient_should_know="k" * 900, source_line="s" * 2000).title) == 500


def test_oversize_request_body_is_413(client):
    r = client.post("/api/extract", content=b"x" * 2_600_000, headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.headers["x-content-type-options"] == "nosniff"


def test_second_turn_on_a_busy_session_is_409_not_a_wait(client):
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    sess = main.store.get(sid)
    assert sess.lock.acquire(blocking=False)
    try:
        r = client.post(f"/api/sessions/{sid}/turn", json={"text": "hello"})
        assert r.status_code == 409 and r.json()["detail"] == "Still working on your last answer."
    finally:
        sess.lock.release()
    client.llm.grades = [GradeOut(verdict="unsure", evidence_quote="", reason="r")]
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "hello"}).status_code == 200
    assert not sess.lock.locked()


def test_turns_are_limited_per_ip(client, monkeypatch):
    from app import guard
    monkeypatch.setattr(guard.turn_limit, "limit", 2)
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    client.llm.grades = [GradeOut(verdict="unsure", evidence_quote="", reason="r") for _ in range(5)]
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "a"}).status_code == 200
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "b"}).status_code == 200
    r = client.post(f"/api/sessions/{sid}/turn", json={"text": "c"})
    assert r.status_code == 429
    r = client.post(f"/api/sessions/{sid}/voice-turn", files={"audio": ("a.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 429


def test_session_stops_after_the_turn_cap_over_the_api(client, monkeypatch):
    from app import guard, session
    monkeypatch.setattr(session, "MAX_TURNS", 3)
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    client.llm.grades = [GradeOut(verdict="unsure", evidence_quote="", reason="r") for _ in range(6)]
    last = None
    for _ in range(4):
        last = client.post(f"/api/sessions/{sid}/turn", json={"text": "hmm"}).json()
    assert last["done"] and last["messages"][-1]["kind"] == "closing"
    assert client.get(f"/api/sessions/{sid}/report").status_code == 200
