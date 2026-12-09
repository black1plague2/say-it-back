import pytest

from app.safety import EMERGENCY_MESSAGE, emergency_phrase


@pytest.mark.parametrize("text", [
    "I have chest pain right now",
    "I can't breathe",
    "i cannot breathe properly",
    "I'm having trouble breathing",
    "I am coughing up blood",
    "I just fainted",
    "my lips are blue",
    "I'm bleeding and it won't stop",
    "I have chest pain right now, what if it is the clot?",
    "I can't breathe right now",
    "I have chest pain at the moment but I would call 911 if it got worse",
    "What should I do? I am having chest pain.",
    "I have chest pain, should I call 911?",
    "Currently my chest pain is getting worse and I would like help",
])
def test_current_emergencies_trigger(text):
    assert emergency_phrase(text)


@pytest.mark.parametrize("text", [
    "If I get chest pain I should call 911",
    "I would go to the emergency room if I couldn't breathe",
    "Call 911 for bleeding that does not stop",
    "I take it twice a day with food",
    "What happens when I have chest pain?",
    "If I had chest pain I would call 911",
    "I would call 911 if I have chest pain, and I take the pill twice a day",
    "Chest pain means I go to the emergency room",
    "",
])
def test_hypotheticals_and_normal_answers_do_not_trigger(text):
    assert not emergency_phrase(text)


def test_emergency_message_is_fixed_and_tells_them_to_get_help():
    assert "911" in EMERGENCY_MESSAGE and "emergency" in EMERGENCY_MESSAGE.lower()
