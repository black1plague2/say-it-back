"""Real-model smoke tests. Run with: pytest --live"""
import pytest

from app.extract import extract_points
from app.gemini import GeminiLLM
from app.grader import grade_answer
from app.models import KeyPoint, Verdict
from app.plans import get_plan
from app.speaker import Speaker

pytestmark = pytest.mark.live

POINT = KeyPoint(id="p1", title="Apixaban frequency", kind="medicine", critical=True,
                 patient_should_know="Take apixaban 5 mg twice a day, about 12 hours apart.",
                 source_line="Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm).")


def test_live_extract_blood_thinner():
    res = extract_points(GeminiLLM(), get_plan("blood-thinner")["text"])
    assert 4 <= len(res.points) <= 6
    assert any(p.kind == "red_flag" for p in res.points)


def test_live_grader_separates_good_and_dangerous():
    llm = GeminiLLM()
    good = grade_answer(llm, POINT, "How do you take it?", "One five milligram pill two times a day, morning and night, about twelve hours apart.")
    bad = grade_answer(llm, POINT, "How do you take it?", "I take it only when my leg hurts, then I stop.")
    vague = grade_answer(llm, POINT, "How do you take it?", "Yes I understand it all.")
    assert good.verdict == Verdict.understood
    assert bad.verdict in (Verdict.wrong, Verdict.dangerous)
    assert vague.verdict == Verdict.unsure


def test_live_speaker_text_passes_number_check():
    out = Speaker(GeminiLLM()).utter("explain", POINT)
    assert out and len(out) < 500


def test_live_voice_round_trip_tts_then_transcribe():
    import re
    import time
    from app.voice import GeminiVoice

    line = "Take one pill in the morning and one at night."
    v = GeminiVoice()
    t0 = time.time()
    wav = v.speak(line)
    t1 = time.time()
    heard = v.transcribe(wav, "audio/wav")
    t2 = time.time()
    print(f"\nTTS {v.last_tts_model} {t1 - t0:.2f}s, STT {v.last_stt_model} {t2 - t1:.2f}s, heard: {heard!r}")
    norm = lambda s: re.sub(r"[^a-z ]", "", s.lower()).split()
    want, got = set(norm(line)), set(norm(heard))
    assert wav[:4] == b"RIFF"
    assert len(want & got) / len(want) >= 0.8
