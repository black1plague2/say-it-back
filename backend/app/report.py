"""Care-team report built from session state. A prompt for a nurse's conversation, not a sign-off."""
from __future__ import annotations

from .session import Session

DISCLAIMER = (
    "This report is a prompt for a conversation with the patient, not a sign-off. "
    "The grader is built to over-flag: when it is unsure it marks a point as not yet. "
    "A clinician stays in charge. Synthetic data only; this is not a medical device."
)

LEVELS = ("unprompted", "after_cue", "after_reteach", "not_yet")


def build_report(s: Session, plan_title: str | None = None) -> dict:
    points = []
    summary = {k: 0 for k in LEVELS}
    summary["not_covered"] = 0
    for st in s._states:
        p = st.point
        passing = [a for a in st.attempts if a.passed]
        words = [a.evidence_quote or a.text for a in passing] or ([st.attempts[-1].text] if st.attempts else [])
        unsafe = [a for a in st.attempts if a.verdict == "dangerous"]
        follow = None
        if not st.finished:
            follow = "Not covered in this session; go through it with the patient."
            summary["not_covered"] += 1
        else:
            summary[st.level] += 1  # type: ignore[index]
            if st.level == "not_yet":
                follow = "Not understood after a hint and a re-teach. Go through this point with the patient in person."
            elif st.level == "after_reteach":
                follow = "Needed a hint and a re-teach. Re-check at the next contact."
            elif st.level == "after_cue":
                follow = ("First answer repeated the wording it was given, then a what-would-you-do question was answered. "
                          "Worth a quick re-check." if st.parroted and not st.cue_used
                          else "Needed a hint. Worth a quick re-check.")
        if unsafe:
            note = f'At one point said something that could be unsafe: "{unsafe[0].text}".'
            follow = f"{note} {follow}" if follow else note
        if st.parroted and (st.cue_used or st.level != "after_cue"):
            note = "First answer repeated the wording it was given, so it was tested with a what-would-you-do question."
            follow = f"{follow} {note}" if follow else note
        points.append({
            "id": p.id, "title": p.title, "kind": p.kind, "critical": p.critical,
            "level": st.level, "patient_words": words, "source_line": p.source_line, "source_excerpt": p.source_excerpt,
            "parroted": st.parroted, "follow_up": follow,
            "attempts": [{"task": a.task, "text": a.text, "verdict": a.verdict, "parrot": a.parrot,
                          "missing": a.missing} for a in st.attempts],
        })
    return {
        "plan_title": plan_title, "points": points, "summary": summary,
        "open_questions": list(s.open_questions), "emergency": s.emergency, "disclaimer": DISCLAIMER,
    }
