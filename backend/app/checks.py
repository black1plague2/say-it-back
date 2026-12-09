"""Pure-code safety checks: parrot detection and number verification."""
from __future__ import annotations

import re

PARROT_THRESHOLD = 0.75
MIN_PHRASING_WORDS = 4   # shorter answers are never called parrots
MIN_RUN = 3              # a shared word run this long counts as echoed phrasing

# v2 rule (9 Dec): a parrot reuses the agent's PHRASING, not its facts. Facts (numbers, dates,
# units, names) must be repeated by any correct answer, so they are ignored when scoring.
# Revised once after the first eval run flagged correct paraphrases; checked on eval/holdout_parrot.jsonl.
_PRONOUNS = {"you": "i", "your": "my", "yours": "mine", "youre": "im", "yourself": "myself", "are": "am"}
_NUMBER_WORDS = set("zero one two three four five six seven eight nine ten eleven twelve half quarter "
                    "once twice".split())
_MONTHS = set("january february march april may june july august september october november december".split())
_UNITS = {"mg", "ml", "am", "pm", "f", "c", "kg", "lb", "lbs", "mcg"}
def _tokens(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+(?:[.\-][0-9]+)?", text.lower().replace("'", ""))
    return [_PRONOUNS.get(t, t) for t in toks]


def _names(agent_text: str) -> set[str]:
    """Capitalised words that are not at a sentence start (Okafor, Lindqvist, Nurse, Dr)."""
    out = set()
    for sentence in re.split(r"[.!?]\s+", agent_text.strip()):
        words = re.findall(r"[A-Za-z]+", sentence)
        out.update(w.lower() for w in words[1:] if w[0].isupper())
    return out


def _is_fact(tok: str, names: set[str]) -> bool:
    return (any(ch.isdigit() for ch in tok) or tok in _NUMBER_WORDS or tok in _MONTHS
            or tok in _UNITS or tok in names)


def _covered_by_runs(a: list[str], p: list[str]) -> list[bool]:
    """For each patient token, is it inside a run of >= MIN_RUN words that also appears in the agent text?"""
    covered = [False] * len(p)
    a_grams = {tuple(a[i:i + MIN_RUN]) for i in range(len(a) - MIN_RUN + 1)}
    for i in range(len(p) - MIN_RUN + 1):
        if tuple(p[i:i + MIN_RUN]) in a_grams:
            for j in range(i, i + MIN_RUN):
                covered[j] = True
    return covered


def parrot_score(agent_text: str, patient_text: str) -> float:
    """0..1: share of the patient's non-fact words that sit inside phrases copied from the agent."""
    a, p = _tokens(agent_text), _tokens(patient_text)
    if not p or not a:
        return 0.0
    names = _names(agent_text)
    covered = _covered_by_runs(a, p)
    phrasing = [c for t, c in zip(p, covered) if not _is_fact(t, names)]
    if len(phrasing) < MIN_PHRASING_WORDS:
        return 0.0
    return round(sum(phrasing) / len(phrasing), 3)


def is_parrot(agent_text: str, patient_text: str) -> bool:
    return parrot_score(agent_text, patient_text) >= PARROT_THRESHOLD


# ---------------------------------------------------------------- numbers

_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90, "hundred": 100,
}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(_WORDS) + r")"
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_UNITS = (
    r"(mg|mcg|ml|g|kg|lbs?|pounds?|litres?|liters?|units?|puffs?|tablets?|pills?|capsules?|drops?|"
    r"teaspoons?|tsp|tablespoons?|tbsp|inhalations?|sprays?|doses?|days?|weeks?|months?|hours?|"
    r"minutes?|mins?|times)\b"
)


def _n(s: str) -> str:
    if s in _WORDS:
        return str(_WORDS[s])
    return str(float(s)).rstrip("0").rstrip(".") if "." in s else str(int(s))


def _unit(u: str) -> str:
    u = {"mins": "minute", "min": "minute", "lbs": "pound", "lb": "pound", "pounds": "pound",
         "liters": "litre", "liter": "litre", "litres": "litre", "tsp": "teaspoon",
         "tbsp": "tablespoon"}.get(u, u)
    return u[:-1] if u.endswith("s") and u not in ("mcg",) and len(u) > 2 else u


def _facts(text: str) -> list[str]:
    t = text.lower()
    out: list[str] = []

    def take(pattern: str, fn):
        nonlocal t
        def repl(m):
            f = fn(m)
            if f:
                out.append(f)
            return " " * len(m.group(0))
        t = re.sub(pattern, repl, t)

    # clock times: 8 pm, 8:30 a.m.
    take(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\b\.?",
         lambda m: f"{int(m.group(1))}{':' + m.group(2) if m.group(2) and m.group(2) != '00' else ''}{m.group(3)}m")
    # dates: 14 March / March 14
    take(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}",
         lambda m: f"{m.group(2)} {int(m.group(1))}")
    take(rf"\b{_MONTH_RE}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b",
         lambda m: f"{m.group(1)} {int(m.group(2))}")
    take(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b",
         lambda m: "date " + "/".join(g for g in m.groups() if g))
    # every N hours
    take(rf"\bevery\s+{_NUM}\s*(hours?|days?|weeks?|minutes?)\b",
         lambda m: f"every {_n(m.group(1))} {m.group(2).rstrip('s')}s")
    # frequencies
    take(r"\b(once|twice)\s+(?:a|per|each|every)\s+(day|week|month)\b",
         lambda m: f"{1 if m.group(1) == 'once' else 2}x/{m.group(2)}")
    take(r"\b(once|twice)\s+(daily|weekly)\b",
         lambda m: f"{1 if m.group(1) == 'once' else 2}x/{'day' if m.group(2) == 'daily' else 'week'}")
    take(rf"\b{_NUM}\s+times\s+(?:a|per|each|every)\s+(day|week|month)\b",
         lambda m: f"{_n(m.group(1))}x/{m.group(2)}")
    # quantities with units
    take(rf"\b{_NUM}\s*-?\s*{_UNITS}", lambda m: f"{_n(m.group(1))} {_unit(m.group(2))}")
    return out


def number_check(agent_text: str, source_text: str) -> list[str]:
    """Return doses/times/dates/frequencies in agent_text that are not in source_text."""
    src = set(_facts(source_text))
    bad: list[str] = []
    for f in _facts(agent_text):
        if f not in src and f not in bad:
            bad.append(f)
    return bad
