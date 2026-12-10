from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

Kind = Literal["medicine", "red_flag", "follow_up"]
Level = Literal["unprompted", "after_cue", "after_reteach", "not_yet"]


class ExtractedPoint(BaseModel):
    """What the extraction model returns for one key point."""
    title: str = Field(description="Short label, e.g. 'Apixaban: how often'")
    kind: Kind
    critical: bool = Field(description="True if getting this wrong could cause serious harm")
    patient_should_know: str = Field(description="One plain sentence: what the patient must be able to say or do")
    source_line: str = Field(description="One line copied EXACTLY, character for character, from the plan text")


class ExtractionOut(BaseModel):
    points: list[ExtractedPoint]


class KeyPoint(ExtractedPoint):
    id: str
    source_excerpt: str | None = None  # source_line plus its list items, when the line ends with ":"


class ExtractionResult(BaseModel):
    points: list[KeyPoint]
    dropped: list[str] = []
    warnings: list[str] = []


class Verdict(str, Enum):
    understood = "understood"
    partial = "partial"
    wrong = "wrong"
    dangerous = "dangerous"
    unsure = "unsure"


class GradeOut(BaseModel):
    verdict: Verdict
    evidence_quote: str = Field(description="Exact words from the patient's answer that justify the verdict; empty if none")
    missing: list[str] = Field(default_factory=list, description="Facts from the key point the patient left out or got wrong")
    reason: str = Field(description="One short sentence")
    emergency_now: bool = Field(default=False, description="Patient reports a dangerous symptom happening right now")
    off_plan_question: bool = Field(default=False, description="Patient asked a question the plan does not answer instead of answering")
    restates_helper: bool = Field(default=False, description="The answer mostly restates the helper's own explanation sentence(s) (same facts, same structure, words swapped or reordered) instead of putting it in the patient's own terms or applying it")
