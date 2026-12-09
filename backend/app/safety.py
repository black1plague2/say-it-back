"""Fixed safety text and the code-side emergency check. Never model-generated."""
from __future__ import annotations

import re

EMERGENCY_MESSAGE = (
    "What you just told me may be an emergency. Please stop this session now. "
    "Call 911 (or your local emergency number) or have someone take you to the nearest emergency room right away. "
    "If you can, call your care team too. I cannot help with emergencies."
)

OFF_PLAN_MESSAGE = "That is a good question, but it is not in your care plan. Please ask your care team about it. I have written it down for them."

_SYMPTOM = (
    r"chest (?:pain|pressure|tightness)|trouble breathing|difficulty breathing|short(?:ness)? of breath|"
    r"(?:can'?t|cannot|can not|unable to) (?:breathe|catch my breath)|coughing up blood|vomiting blood|"
    r"faint(?:ed|ing)|passed out|passing out|blue lips|lips are blue|(?:bleeding|blood).{0,25}(?:won'?t|will not|does ?n'?t|not) stop|"
    r"worst headache|face (?:is )?droop|can'?t move (?:my )?(?:arm|leg)|slurred speech|swelling (?:of|in) (?:my )?(?:face|lips|throat)|"
    r"throat (?:is )?closing"
)
_CONDITIONAL = r"\b(if|would|should|whenever|when|in case|suppose|what happens|what do|what to do|unless|call 911 for|go to the emergency)\b"
_PRESENT = (r"\b(i have|i'?m having|i am having|i'?ve got|i feel|i am|i'?m|i just|right now|now|currently|at the moment|my)\b"
            r"|(?:can'?t|cannot|can not) (?:breathe|catch)")
_CLAUSE_SPLIT = r"[.,;:!?\n]+|\bbut\b|\bhowever\b"


def emergency_phrase(text: str) -> bool:
    """A symptom with a present-tense marker in the same clause is an emergency.
    A conditional word only cancels it when it comes before the symptom in that clause ("if I get chest pain")."""
    t = text.lower().replace("’", "'")
    for clause in re.split(_CLAUSE_SPLIT, t):
        sym = re.search(_SYMPTOM, clause)
        if not sym:
            continue
        if re.search(_CONDITIONAL, clause[:sym.start()]):
            continue
        if re.search(_PRESENT, clause):
            return True
    return False
