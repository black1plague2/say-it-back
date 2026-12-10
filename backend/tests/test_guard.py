import importlib

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import guard, main
from tests.test_api import RoutingLLM, client  # noqa: F401  (client fixture)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def req(headers=None, host="9.9.9.9"):
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": (host, 1234) if host else None})


# --- client ip
def test_client_ip_uses_last_forwarded_hop():
    assert guard.client_ip(req({"X-Forwarded-For": "1.1.1.1, 2.2.2.2, 3.3.3.3"})) == "3.3.3.3"


def test_client_ip_a_spoofed_first_entry_does_not_matter():
    assert guard.client_ip(req({"X-Forwarded-For": "6.6.6.6, 8.8.8.8"})) == "8.8.8.8"


def test_client_ip_single_entry_and_spaces():
    assert guard.client_ip(req({"X-Forwarded-For": "  4.4.4.4 "})) == "4.4.4.4"


def test_client_ip_falls_back_to_socket_address():
    assert guard.client_ip(req()) == "9.9.9.9"
    assert guard.client_ip(req({"X-Forwarded-For": ""})) == "9.9.9.9"
    assert guard.client_ip(req(host=None)) == "unknown"


# --- breaker
def test_breaker_trips_at_the_cap_and_recovers_after_an_hour():
    clock = Clock()
    b = guard.CircuitBreaker(cap=3, window=3600, clock=clock)
    for _ in range(2):
        b.record()
    assert not b.open
    b.record()
    assert b.open
    with pytest.raises(guard.ModelBusy):
        b.record()
    assert b.open
    clock.t += 1800
    assert b.open  # calls are still inside the hour
    clock.t += 1801
    assert not b.open
    b.record()  # works again


def test_breaker_cap_comes_from_env(monkeypatch):
    monkeypatch.setenv("MAX_MODEL_CALLS_PER_HOUR", "7")
    assert guard.CircuitBreaker().cap == 7
    monkeypatch.setenv("MAX_MODEL_CALLS_PER_HOUR", "junk")
    assert guard.CircuitBreaker().cap == 1500


# --- per-ip limiter through the API
def test_extract_is_limited_per_ip(client):
    for _ in range(10):
        assert client.post("/api/extract", json={"text": "Take one pill daily."}).status_code != 429
    r = client.post("/api/extract", json={"text": "Take one pill daily."})
    assert r.status_code == 429
    assert "too many" in r.json()["detail"].lower()


def test_limit_is_per_ip_not_global(client):
    for _ in range(10):
        client.post("/api/extract", json={"text": "x"}, headers={"X-Forwarded-For": "1.1.1.1"})
    assert client.post("/api/extract", json={"text": "x"}, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 429
    assert client.post("/api/extract", json={"text": "x"}, headers={"X-Forwarded-For": "2.2.2.2"}).status_code != 429


def test_session_create_is_limited_per_ip(client):
    for _ in range(20):
        assert client.post("/api/sessions", json={"plan_id": "blood-thinner"}).status_code == 200
    r = client.post("/api/sessions", json={"plan_id": "blood-thinner"})
    assert r.status_code == 429


def test_limiter_window_uses_injected_clock():
    clock = Clock()
    lim = guard.RateLimiter(limit=2, window=3600, clock=clock)
    assert lim.allow("a") and lim.allow("a") and not lim.allow("a")
    clock.t += 3601
    assert lim.allow("a")


# --- breaker through the API
def trip():
    guard.breaker.cap = 0
    with pytest.raises(guard.ModelBusy):
        guard.breaker.record()


def test_open_breaker_gives_503_on_model_endpoints_but_not_free_ones(client, monkeypatch):
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    trip()
    monkeypatch.setattr(main, "FIXTURE_DIR", main.Path(main.__file__).parent / "fixtures")
    for r in (client.post("/api/extract", json={"text": "x"}),
              client.post("/api/sessions", json={"plan_id": "blood-thinner"}),
              client.post(f"/api/sessions/{sid}/turn", json={"text": "hi"})):
        assert r.status_code == 503
        assert "resting" in r.json()["detail"] and "sample session" in r.json()["detail"]
    assert client.get("/api/sample-session").status_code == 200
    assert client.get("/api/plans").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/eval").status_code in (200, 404)


def test_model_busy_raised_inside_a_call_becomes_503(client):
    class Busy(RoutingLLM):
        def structured(self, schema, prompt, system=None):
            raise guard.ModelBusy()
    main.app.dependency_overrides[main.get_llm] = lambda: Busy()
    assert client.post("/api/extract", json={"text": "Take one pill daily."}).status_code == 503


def test_busy_is_not_retried_or_wrapped_by_gemini(monkeypatch):
    from app import gemini
    llm = gemini.GeminiLLM(retries=1, hedge_s=None)
    calls = []

    def boom():
        calls.append(1)
        raise guard.ModelBusy()
    with pytest.raises(guard.ModelBusy):
        llm._call(boom)
    assert len(calls) == 1
    llm2 = gemini.GeminiLLM(retries=1, hedge_s=4.0)
    with pytest.raises(guard.ModelBusy):
        llm2._call(boom)


def test_gemini_and_voice_calls_are_counted(monkeypatch):
    import types
    from app import gemini, voice

    class M:
        def generate_content(self, **kw):
            return types.SimpleNamespace(text="ok", parsed=None)
    monkeypatch.setattr(gemini, "get_client", lambda: types.SimpleNamespace(models=M()))
    gemini.GeminiLLM(retries=0).text("hi")
    assert guard.breaker.count == 1
    monkeypatch.setattr(voice, "get_client", lambda: types.SimpleNamespace(models=M()))
    voice.GeminiVoice().transcribe(b"x", "audio/wav")
    assert guard.breaker.count == 2


def test_breaker_stops_real_gemini_calls_when_open(monkeypatch):
    import types
    from app import gemini

    class M:
        def generate_content(self, **kw):
            raise AssertionError("must not be reached")
    monkeypatch.setattr(gemini, "get_client", lambda: types.SimpleNamespace(models=M()))
    guard.breaker.cap = 0
    with pytest.raises(guard.ModelBusy):
        gemini.GeminiLLM(retries=1, hedge_s=None).text("hi")


# --- headers
def test_security_headers_on_every_response(client):
    for path in ("/api/health", "/api/plans", "/nope-not-here"):
        r = client.get(path)
        h = r.headers
        assert h["x-content-type-options"] == "nosniff"
        assert h["referrer-policy"] == "no-referrer"
        assert h["strict-transport-security"] == "max-age=31536000"
        assert h["permissions-policy"] == "microphone=(self), camera=()"
        csp = h["content-security-policy"]
        assert csp == guard.CSP
        for part in ("default-src 'self'", "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'", "media-src 'self' blob:",
                     "connect-src 'self'", "img-src 'self' data:", "font-src https://fonts.gstatic.com",
                     "style-src 'self' https://fonts.googleapis.com 'unsafe-inline'"):
            assert part in csp


def test_headers_also_on_429(client):
    for _ in range(10):
        client.post("/api/extract", json={"text": "x"})
    r = client.post("/api/extract", json={"text": "x"})
    assert r.status_code == 429 and r.headers["x-content-type-options"] == "nosniff"


# --- docs
def test_docs_on_by_default(monkeypatch):
    monkeypatch.delenv("ENV", raising=False)
    m = importlib.reload(main)
    try:
        c = TestClient(m.app)
        assert c.get("/openapi.json").status_code == 200
        assert c.get("/docs").status_code == 200
    finally:
        monkeypatch.delenv("ENV", raising=False)
        importlib.reload(main)


def test_docs_off_in_prod(monkeypatch):
    monkeypatch.setenv("ENV", "prod")
    m = importlib.reload(main)
    try:
        assert m.app.docs_url is None and m.app.openapi_url is None and m.app.redoc_url is None
        c = TestClient(m.app)
        for path in ("/openapi.json", "/docs", "/redoc"):
            r = c.get(path)  # a built front end may answer with its own page, never with the API schema
            assert "json" not in r.headers["content-type"] and "swagger" not in r.text.lower()
    finally:
        monkeypatch.delenv("ENV", raising=False)
        importlib.reload(main)


# --- daily cap (I1-S1): a 24 h breaker next to the hourly one
def test_daily_cap_blocks_calls_even_when_the_hourly_cap_has_room():
    guard.reset()
    guard.breaker.cap = 100
    guard.daily_breaker.cap = 2
    guard.record_model_call()
    guard.record_model_call()
    with pytest.raises(guard.ModelBusy):
        guard.record_model_call()
    assert guard.model_busy()
    guard.reset()


def test_a_refused_call_is_not_counted_against_either_cap():
    guard.reset()
    guard.breaker.cap = 1
    guard.daily_breaker.cap = 5
    guard.record_model_call()
    with pytest.raises(guard.ModelBusy):
        guard.record_model_call()
    assert guard.daily_breaker.count == 1
    guard.reset()


def test_daily_cap_comes_from_env(monkeypatch):
    monkeypatch.setenv("MAX_MODEL_CALLS_PER_DAY", "9")
    guard.reset()
    assert guard.daily_breaker.cap == 9
    assert guard.daily_breaker.window == 24 * 3600
    monkeypatch.delenv("MAX_MODEL_CALLS_PER_DAY")
    guard.reset()
    assert guard.daily_breaker.cap == guard.DEFAULT_MAX_CALLS_PER_DAY


def test_open_daily_breaker_gives_503_on_model_endpoints(client, monkeypatch):
    monkeypatch.setattr(main, "FIXTURE_DIR", main.Path(main.__file__).parent / "fixtures")
    sid = client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()["session_id"]
    guard.daily_breaker.cap = 0
    r = client.post(f"/api/sessions/{sid}/turn", json={"text": "hi"})
    assert r.status_code == 503 and "resting" in r.json()["detail"]
    assert client.get("/api/sample-session").status_code == 200
    guard.reset()


def test_busy_message_does_not_say_demo():
    assert "demo" not in guard.BUSY_MESSAGE.lower()
