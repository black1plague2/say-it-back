from app.grader import baseline_grade, grade_answer, is_echo, is_pass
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


def test_helper_text_goes_into_the_prompt_and_restates_helper_comes_back():
    llm = FakeLLM(structured=[g("understood", "two times every day", restates_helper=True)])
    gr = grade_answer(llm, POINT, "How often?", "I take it two times every day", helper_text="Remember: twice daily, 12 hours apart.")
    assert gr.restates_helper
    prompt = llm.calls[0][1]
    assert "Remember: twice daily, 12 hours apart." in prompt
    assert "<<<\nI take it two times every day\n>>>" in prompt  # patient text still delimited


def test_no_helper_text_means_no_helper_section_in_the_prompt():
    llm = FakeLLM(structured=[g("understood", "two times every day")])
    grade_answer(llm, POINT, "How often?", "I take it two times every day")
    assert "HELPER" not in llm.calls[0][1]


def test_echo_v2_off_leaves_the_prompt_without_helper_text_and_ignores_the_flag(monkeypatch):
    monkeypatch.setenv("ECHO_V2", "0")
    llm = FakeLLM(structured=[g("understood", "two times every day", restates_helper=True)])
    gr = grade_answer(llm, POINT, "How often?", "I take it two times every day", helper_text="Remember: twice daily.")
    assert "Remember: twice daily." not in llm.calls[0][1]
    assert not is_echo(gr, parrot=False)


def test_combined_echo_is_the_code_rule_or_the_grader_flag():
    assert is_echo(g("understood", "x", restates_helper=True), parrot=False)
    assert is_echo(g("understood", "x"), parrot=True)
    assert not is_echo(g("understood", "x"), parrot=False)


# --- echo v2 first-person guard (added after the dev run flagged 9/45 genuine answers; set before the holdout run)
def _g(restates: bool):
    from app.models import GradeOut, Verdict
    return GradeOut(verdict=Verdict.understood, evidence_quote="x", missing=[], emergency_now=False,
                    off_plan_question=False, reason="r", restates_helper=restates)


def test_first_person_answer_is_not_an_echo_even_if_the_grader_says_it_restates():
    from app.grader import is_echo
    assert not is_echo(_g(True), False, "If the fever is still over 102 after two days I call the clinic.")
    assert not is_echo(_g(True), False, "My next visit is on April 6 and I'll bring my inhaler.")


def test_second_person_restatement_is_an_echo():
    from app.grader import is_echo
    assert is_echo(_g(True), False, "You should take it as soon as you remember the same day, not two at once.")


def test_plain_code_parrot_is_an_echo_regardless_of_voice():
    from app.grader import is_echo
    assert is_echo(_g(False), True, "I take it as soon as I remember, never two at once.")


def test_no_restatement_no_parrot_is_not_an_echo():
    from app.grader import is_echo
    assert not is_echo(_g(False), False, "You take it when you remember.")
