from app.excerpt import source_excerpt, with_excerpts
from app.models import KeyPoint
from app.plans import get_plan

PLAN = get_plan("blood-thinner")["text"]
INTRO = "Call 911 or go to the emergency room right away if you have:"


def test_list_intro_gets_its_items_until_blank_line():
    ex = source_excerpt(PLAN, INTRO)
    lines = ex.splitlines()
    assert lines[0] == INTRO and len(lines) == 5
    assert lines[-1] == "- Sudden chest pain or trouble breathing"
    assert "Follow-up" not in ex


def test_plain_line_has_no_excerpt():
    assert source_excerpt(PLAN, "Bring all your medicine bottles to the visit.") is None


def test_stops_at_non_list_line_and_handles_numbers():
    text = "Watch for:\n1. Fever\n2) Rash\nCall us if it gets worse.\n- not part of it"
    assert source_excerpt(text, "Watch for:") == "Watch for:\n1. Fever\n2) Rash"


def test_colon_line_without_items_or_not_found_is_none():
    assert source_excerpt("Note:\n\n- late item", "Note:") is None
    assert source_excerpt("abc", "Missing:") is None


def test_with_excerpts_fills_and_clears():
    p = KeyPoint(id="p1", title="t", kind="red_flag", critical=True, patient_should_know="k", source_line=INTRO)
    assert with_excerpts([p], PLAN)[0].source_excerpt.startswith(INTRO + "\n- Bleeding")
    assert with_excerpts([p], None)[0].source_excerpt is None
