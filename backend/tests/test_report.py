from app.models import GradeOut
from app.report import DISCLAIMER, build_report
from app.session import Session
from tests.test_session import FakeGrader, FakeSpeaker, G, kp


def run(points, grades, texts):
    s = Session(points, FakeGrader(*grades), FakeSpeaker())
    s.start()
    for t in texts:
        s.turn(t)
    return s


def test_report_levels_evidence_and_source_lines():
    s = run([kp(1), kp(2)], [G("understood", "with breakfast daily"), G("wrong", ""), G("wrong", ""), G("wrong", "")],
            ["with breakfast daily", "at night", "at lunch", "no idea"])
    r = build_report(s)
    p1, p2 = r["points"]
    assert p1["level"] == "unprompted" and p1["patient_words"] == ["with breakfast daily"]
    assert p1["source_line"] == kp(1).source_line
    assert p2["level"] == "not_yet" and p2["follow_up"]
    assert r["summary"]["not_yet"] == 1 and r["summary"]["unprompted"] == 1
    assert r["disclaimer"] == DISCLAIMER


def test_report_never_says_cleared():
    s = run([kp(1)], [G("understood", "x y")], ["x y z"])
    assert "cleared" not in str(build_report(s)).lower().replace("not a sign-off", "")


def test_open_questions_and_emergency_are_reported():
    s = run([kp(1)], [GradeOut(verdict="unsure", evidence_quote="", reason="r", off_plan_question=True)],
            ["Can I have wine?"])
    assert build_report(s)["open_questions"] == ["Can I have wine?"]
    s2 = run([kp(1)], [], ["I can't breathe"])
    r = build_report(s2)
    assert r["emergency"] and r["points"][0]["level"] is None and "not covered" in r["points"][0]["follow_up"].lower()


def test_dangerous_answer_is_flagged_for_follow_up():
    s = run([kp(1)], [G("dangerous", "double dose"), G("understood", "with breakfast")], ["I take a double dose", "with breakfast daily"])
    r = build_report(s)["points"][0]
    assert r["level"] == "after_cue" and "unsafe" in r["follow_up"].lower()


def test_parrot_is_noted():
    s = run([kp(1)], [G("understood"), G("understood", "x y z")], [kp(1).patient_should_know, "I would take it later"])
    assert build_report(s)["points"][0]["parroted"] is True


def test_parroted_point_is_after_cue_and_next_step_says_why():
    s = run([kp(1)], [G("understood"), G("understood", "x y z")], [kp(1).patient_should_know, "I would take it later"])
    p = build_report(s)["points"][0]
    assert p["level"] == "after_cue"
    assert "repeated the wording" in p["follow_up"].lower() and "needed a hint" not in p["follow_up"].lower()
    assert build_report(s)["summary"]["after_cue"] == 1 and build_report(s)["summary"]["unprompted"] == 0
