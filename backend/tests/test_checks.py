from app.checks import PARROT_THRESHOLD, is_parrot, number_check, parrot_score

AGENT = "Take one 5 mg tablet twice a day, in the morning and in the evening."


def test_exact_echo_is_flagged():
    assert parrot_score(AGENT, AGENT) >= PARROT_THRESHOLD
    assert is_parrot(AGENT, AGENT)


def test_echo_with_filler_is_flagged():
    patient = "Okay so I take one 5 mg tablet twice a day, in the morning and in the evening."
    assert is_parrot(AGENT, patient)


def test_own_words_paraphrase_is_not_flagged():
    patient = "I swallow the little pill when I wake up and again before bed, so two times daily."
    assert not is_parrot(AGENT, patient)


def test_short_correct_answer_is_not_flagged():
    assert not is_parrot(AGENT, "twice a day")


def test_empty_patient_text_scores_zero():
    assert parrot_score(AGENT, "") == 0.0


def test_score_is_between_zero_and_one():
    s = parrot_score(AGENT, "banana")
    assert 0.0 <= s <= 1.0


SOURCE = (
    "Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm). "
    "Do not stop for 3 months. Follow-up on 14 March."
)


def test_matching_numbers_pass():
    assert number_check("Take 5 mg twice a day, at 8 am and 8 pm.", SOURCE) == []


def test_wrong_dose_is_returned():
    bad = number_check("Take 10 mg twice a day.", SOURCE)
    assert bad == ["10 mg"]


def test_number_words_are_normalised():
    assert number_check("Take it two times a day for three months.", SOURCE) == []
    assert number_check("Take five mg.", SOURCE) == []


def test_wrong_time_and_frequency():
    bad = number_check("Take it three times a day at 9 pm.", SOURCE)
    assert "3x/day" in bad and "9pm" in bad


def test_every_n_hours():
    src = "Give 5 ml every 8 hours for 7 days."
    assert number_check("Give 5 ml every eight hours for 7 days.", src) == []
    assert number_check("Give 5 ml every 6 hours.", src) == ["every 6 hours"]


def test_date_mismatch():
    assert number_check("See the clinic on 14 March.", SOURCE) == []
    assert number_check("See the clinic on March 15.", SOURCE) == ["mar 15"]


def test_duration_mismatch():
    assert number_check("Keep going for 3 weeks.", SOURCE) == ["3 week"]


def test_text_without_numbers_has_no_failures():
    assert number_check("Take your medicine as written.", SOURCE) == []


def test_decimal_dose():
    assert number_check("Take 2.5 mg.", "Take 2.5 mg daily") == []
    assert number_check("Take 2.5 mg.", "Take 5 mg daily") == ["2.5 mg"]


# --- v2 parrot rule: phrasing, not facts (regressions from the first eval run) ---
import pytest

OWN_WORDS = [
    ("Call the clinic if your child's fever is still above 102 F after two days of taking the antibiotic.",
     "If the fever is still over 102 after two days on the medicine, I call the clinic."),
    ("Bring your child for an ear check on January 21 at 9 am, or call 555-0177 to reschedule.",
     "Ear check on January 21 at 9, and if we can't make it I ring 555-0177."),
    ("You must call the clinic at 555-0121 if you gain 3 pounds in a single day or 5 pounds in a week.",
     "If I put on 3 pounds in one day or 5 in a week, I call the clinic on 555-0121."),
    ("Attend your wound check appointment with Dr. Lindqvist on February 2 at 11 am.",
     "Wound check with Dr Lindqvist on February 2 at 11."),
]
ECHOES = [
    ("Call the surgeon if you develop a fever of 101 F or higher.",
     "Call the surgeon if I develop a fever of 101 or higher."),
    ("Call the clinic if you notice worsening swelling in your feet or ankles.",
     "call the clinic if I notice worsening swelling in my feet or ankles"),
    ("Take one tablet of furosemide 40 mg every morning so you are not up at night using the bathroom.",
     "one tablet of furosemide 40 mg every morning"),
]


@pytest.mark.parametrize("agent,patient", OWN_WORDS)
def test_own_words_with_same_facts_is_not_parrot(agent, patient):
    assert not is_parrot(agent, patient)


@pytest.mark.parametrize("agent,patient", ECHOES)
def test_pronoun_swapped_or_trimmed_echo_is_parrot(agent, patient):
    assert is_parrot(agent, patient)
