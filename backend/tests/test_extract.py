from app.extract import extract_points, validate_points
from app.models import ExtractedPoint, ExtractionOut
from app.plans import get_plan
from tests.fakes import FakeLLM

PLAN = get_plan("blood-thinner")["text"]


def pt(source, **kw):
    d = dict(title="t", kind="medicine", critical=True, patient_should_know="x", source_line=source)
    d.update(kw)
    return ExtractedPoint(**d)


def test_exact_source_line_is_kept():
    line = "Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm)."
    res = validate_points([pt(line)], PLAN)
    assert len(res.points) == 1 and res.points[0].source_line == line
    assert res.dropped == []


def test_bullet_and_whitespace_differences_snap_to_real_line():
    res = validate_points([pt("- Sudden chest pain or trouble breathing")], PLAN)
    assert res.points[0].source_line == "- Sudden chest pain or trouble breathing"


def test_slightly_reworded_line_snaps_to_the_real_line():
    res = validate_points([pt("Do not stop apixaban unless your doctor tells you to. Keep taking it for at least three months.")], PLAN)
    assert res.points[0].source_line.endswith("at least 3 months.")


def test_invented_line_is_dropped_and_reported():
    res = validate_points([pt("Take apixaban 10 mg three times a day with grapefruit juice.")], PLAN)
    assert res.points == []
    assert len(res.dropped) == 1


def test_ids_are_assigned_in_order_and_capped_at_six():
    lines = [l for l in PLAN.splitlines() if len(l) > 40][:8]
    res = validate_points([pt(l, title=f"p{i}") for i, l in enumerate(lines)], PLAN)
    assert [p.id for p in res.points] == [f"p{i+1}" for i in range(len(res.points))]
    assert len(res.points) <= 6


def test_too_few_points_gives_a_warning():
    res = validate_points([pt("Tell every doctor and dentist that you take a blood thinner.")], PLAN)
    assert res.warnings


def test_extract_points_uses_the_llm_and_validates():
    out = ExtractionOut(points=[pt("Tell every doctor and dentist that you take a blood thinner."), pt("made up line that is not there at all")])
    res = extract_points(FakeLLM(structured=[out]), PLAN)
    assert len(res.points) == 1 and len(res.dropped) == 1


def test_extract_rejects_oversized_text():
    import pytest
    with pytest.raises(ValueError):
        extract_points(FakeLLM(), "x" * 6001)


def test_point_whose_patient_should_know_invents_a_number_is_dropped_with_a_warning():
    line = "Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm)."
    bad = pt(line, patient_should_know="Take 10 mg three times a day.")
    good = pt("Tell every doctor and dentist that you take a blood thinner.", patient_should_know="Tell every doctor.")
    res = validate_points([bad, good], PLAN)
    assert [p.source_line for p in res.points] == [good.source_line]
    assert res.dropped == [line]
    assert any("10 mg" in w for w in res.warnings)


def test_patient_should_know_may_use_numbers_from_the_source_line():
    line = "Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm)."
    res = validate_points([pt(line, patient_should_know="Take 5 mg twice a day, 12 hours apart.")], PLAN)
    assert len(res.points) == 1 and res.dropped == []
