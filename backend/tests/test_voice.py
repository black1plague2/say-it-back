import io
import wave

import pytest

from app import main, voice
from app.models import GradeOut
from app.voice import AudioRejected, RateLimiter, check_audio, pcm_to_wav, to_wav
from tests.test_api import client  # noqa: F401  (fixture)


def webm(n=5000):
    return b"\x1a\x45\xdf\xa3" + b"\x00" * n


class FakeVoice:
    def __init__(self, transcript="I take it twice a day"):
        self.transcript, self.spoken, self.heard = transcript, [], []

    def transcribe(self, audio, mime):
        self.heard.append((len(audio), mime))
        return self.transcript

    def speak(self, text):
        self.spoken.append(text)
        return pcm_to_wav(b"\x00\x00" * 100)


@pytest.fixture
def fv(client):
    v = FakeVoice()
    main.app.dependency_overrides[main.get_voice] = lambda: v
    main._voice_limit = RateLimiter(30, 60)
    main._tts_limit = RateLimiter(60, 60)
    return v


def sid_of(client):
    return client.post("/api/sessions", json={"plan_id": "blood-thinner"}).json()


def post_audio(client, sid, data=None, ctype="audio/webm;codecs=opus", **form):
    return client.post(f"/api/sessions/{sid}/voice-turn", files={"audio": ("a.webm", data or webm(), ctype)}, data=form)


# ---- audio limits
def test_check_audio_accepts_webm_with_codecs_param():
    assert check_audio(webm(), "audio/webm;codecs=opus") == "audio/webm"


def test_check_audio_rejects_type_size_and_fake_headers():
    with pytest.raises(AudioRejected):
        check_audio(webm(), "application/pdf")
    with pytest.raises(AudioRejected):
        check_audio(webm(voice.MAX_AUDIO_BYTES), "audio/webm")
    with pytest.raises(AudioRejected):
        check_audio(b"MZ" + b"\x00" * 5000, "audio/webm")  # an executable pretending to be audio
    with pytest.raises(AudioRejected):
        check_audio(webm(10), "audio/webm")  # nothing recorded


def test_check_audio_rejects_long_wav():
    long_wav = pcm_to_wav(b"\x00\x00" * 16000 * 40, rate=16000)  # 40 s, 1.2 MB
    with pytest.raises(AudioRejected):
        check_audio(long_wav, "audio/wav")
    assert check_audio(pcm_to_wav(b"\x00\x00" * 16000 * 5, rate=16000), "audio/wav") == "audio/wav"


# ---- WAV wrapper
def test_pcm_to_wav_is_a_valid_24k_mono_wav():
    pcm = b"\x01\x00" * 2400
    w = wave.open(io.BytesIO(pcm_to_wav(pcm)))
    assert (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (24000, 1, 2, 2400)


def test_to_wav_wraps_pcm_by_mime_rate_and_passes_wav_through():
    w = wave.open(io.BytesIO(to_wav(b"\x00\x00" * 100, "audio/L16;codec=pcm;rate=16000")))
    assert w.getframerate() == 16000
    ready = pcm_to_wav(b"\x00\x00" * 10)
    assert to_wav(ready, "audio/wav") is ready


def test_rate_limiter_window():
    t = [0.0]
    rl = RateLimiter(2, 10, clock=lambda: t[0])
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a") and rl.allow("b")
    t[0] = 11
    assert rl.allow("a")


# ---- endpoints
def test_voice_turn_goes_through_turn_and_returns_transcript(client, fv):
    first = sid_of(client)
    client.llm.grades = [GradeOut(verdict="understood", evidence_quote="twice a day", reason="r")]
    r = post_audio(client, first["session_id"])
    assert r.status_code == 200
    body = r.json()
    assert body["transcript"] == "I take it twice a day" and body["sent"] is True
    assert body["messages"][-1]["kind"] == "apply" and body["messages"][0]["id"]
    assert fv.heard == [(len(webm()), "audio/webm")]
    sess = main.store.get(first["session_id"])
    assert [t["text"] for t in sess.transcript if t["role"] == "patient"] == ["I take it twice a day"]


def test_voice_turn_preview_does_not_advance_the_session(client, fv):
    first = sid_of(client)
    r = post_audio(client, first["session_id"], send="false")
    assert r.json() == {"transcript": "I take it twice a day", "sent": False}
    assert not [t for t in main.store.get(first["session_id"]).transcript if t["role"] == "patient"]


def test_voice_turn_emergency_words_still_stop_the_session(client, fv):
    fv.transcript = "I can't breathe"
    r = post_audio(client, sid_of(client)["session_id"]).json()
    assert r["emergency"] and "911" in r["messages"][-1]["text"]


def test_voice_turn_rejections(client, fv):
    sid = sid_of(client)["session_id"]
    assert post_audio(client, sid, ctype="text/plain").status_code == 415
    assert post_audio(client, sid, data=webm(voice.MAX_AUDIO_BYTES)).status_code == 413
    assert post_audio(client, sid, data=b"MZ" + b"0" * 5000).status_code == 422
    fv.transcript = ""
    assert post_audio(client, sid).status_code == 422
    assert post_audio(client, "nope").status_code == 404
    assert not main.store.get(sid).transcript or all(t["role"] == "agent" for t in main.store.get(sid).transcript)


def test_voice_turn_model_failure_is_502(client, fv):
    def boom(*a):
        raise RuntimeError("down")
    fv.transcribe = boom
    assert post_audio(client, sid_of(client)["session_id"]).status_code == 502


def test_voice_turn_is_rate_limited_per_session(client, fv):
    main._voice_limit = RateLimiter(2, 60)
    sid = sid_of(client)["session_id"]
    codes = [post_audio(client, sid, send="false").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_tts_speaks_only_server_produced_message_ids(client, fv):
    first = sid_of(client)
    sid, m0 = first["session_id"], first["messages"][0]
    r = client.post(f"/api/sessions/{sid}/tts", json={"message_id": m0["id"]})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content[:4] == b"RIFF"
    assert fv.spoken == [m0["text"]]
    assert client.post(f"/api/sessions/{sid}/tts", json={"message_id": "m999"}).status_code == 404
    assert client.post(f"/api/sessions/{sid}/tts", json={"text": "say anything"}).status_code == 422
    assert client.post("/api/tts", json={"text": "say anything"}).status_code in (404, 405)
    assert fv.spoken == [m0["text"]]  # nothing else was ever synthesized


def test_tts_message_ids_do_not_cross_sessions(client, fv):
    a, b = sid_of(client), sid_of(client)
    only_in_a = "m3"
    main.store.get(a["session_id"]).spoken[only_in_a] = "x"
    assert client.post(f"/api/sessions/{b['session_id']}/tts", json={"message_id": only_in_a}).status_code == 404


def test_tts_rate_limit(client, fv):
    main._tts_limit = RateLimiter(1, 60)
    first = sid_of(client)
    url, mid = f"/api/sessions/{first['session_id']}/tts", {"message_id": first["messages"][0]["id"]}
    assert client.post(url, json=mid).status_code == 200
    assert client.post(url, json=mid).status_code == 429


def test_gemini_voice_caches_tts_by_text(monkeypatch):
    calls = []

    class Part:
        mime_type, data = "audio/L16;codec=pcm;rate=24000", b"\x00\x00" * 50

    class R:
        candidates = [type("X", (), {"content": type("C", (), {"parts": [type("P", (), {"inline_data": Part})]})})]

    class M:
        def generate_content(self, **kw):
            calls.append(kw["model"])
            return R

    monkeypatch.setattr(voice, "get_client", lambda: type("C", (), {"models": M()}))
    v = voice.GeminiVoice()
    a, b = v.speak("Hello there."), v.speak("Hello there.")
    assert a == b and a[:4] == b"RIFF" and len(calls) == 1


def test_tts_input_is_capped_at_500_characters(monkeypatch):
    sent = []

    class Part:
        mime_type, data = "audio/L16;codec=pcm;rate=24000", b"\x00\x00" * 50

    class R:
        candidates = [type("X", (), {"content": type("C", (), {"parts": [type("P", (), {"inline_data": Part})]})})]

    class M:
        def generate_content(self, **kw):
            sent.append(kw["contents"])
            return R

    monkeypatch.setattr(voice, "get_client", lambda: type("C", (), {"models": M()}))
    voice.GeminiVoice().speak("w" * 5000)
    assert len(sent[0]) == 500
