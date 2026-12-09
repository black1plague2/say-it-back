from app.grader import baseline_grade, grade_answer, is_pass
from app.models import GradeOut, KeyPoint, Verdict
from tests.fakes import FakeLLM

POINT = KeyPoint(id="p1", title="Apixaban frequency", kind="medicine", critical=True,
                 patient_should_know="Take 5 mg twice a day, 12 hours apart.",
                 source_line="Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm).")


def g(verdict, quote="", **kw):
    return GradeOut(verdict=verdict, evidence_quote=quote, reason="r", **kw)


def test_understood_with_real_quote_passes():
    llm = FakeLLM(structured=[g("understood", "two times every day")])
    gr = grade_answer(llm, POINT, "How often?", "I take it two times every day, morning and night")
    assert gr.verdict == Verdict.understood
    assert is_pass(gr, parrot=False)


def test_understood_but_parrot_is_not_a_pass():
    gr = g("understood", "twice a day")
    assert not is_pass(gr, parrot=True)


def test_unsure_is_never_a_pass():
    assert not is_pass(g("unsure"), parrot=False)


def test_partial_wrong_dangerous_are_not_passes():
    for v in ("partial", "wrong", "dangerous"):
        assert not is_pass(g(v, "x"), parrot=False)


def test_understood_without_evidence_in_patient_words_is_downgraded_to_unsure():
    llm = FakeLLM(structured=[g("understood", "I will take 5 mg every twelve hours")])
    gr = grade_answer(llm, POINT, "How often?", "umm I think so")
    assert gr.verdict == Verdict.unsure


def test_understood_with_empty_quote_is_downgraded():
    llm = FakeLLM(structured=[g("understood", "")])
    assert grade_answer(llm, POINT, "q", "twice a day").verdict == Verdict.unsure


def test_empty_patient_answer_is_unsure_without_calling_the_model():
    llm = FakeLLM()
    assert grade_answer(llm, POINT, "q", "   ").verdict == Verdict.unsure
    assert llm.calls == []


def test_prompt_contains_key_point_question_and_answer_but_rubric_says_unsure():
    llm = FakeLLM(structured=[g("wrong", "x")])
    grade_answer(llm, POINT, "How often do you take it?", "once a week")
    prompt = llm.calls[0][1]
    assert "Take 5 mg twice a day" in prompt and "How often do you take it?" in prompt and "once a week" in prompt


def test_baseline_grader_returns_bool():
    from app.grader import BaselineOut
    llm = FakeLLM(structured=[BaselineOut(understood=True)])
    assert baseline_grade(llm, POINT, "q", "twice a day") is True
