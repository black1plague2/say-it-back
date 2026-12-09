"""source_excerpt: a source line that introduces a list ("...if you have:") plus the list lines under it."""
from __future__ import annotations

import re

from .models import KeyPoint

_LIST_ITEM = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+\S")


def source_excerpt(plan_text: str, source_line: str) -> str | None:
    """Return the line plus its list items when the line ends with ':'; otherwise None."""
    if not source_line.rstrip().endswith(":"):
        return None
    lines = plan_text.splitlines()
    for i, l in enumerate(lines):
        if l.strip() == source_line.strip():
            items = []
            for nxt in lines[i + 1:]:
                if not nxt.strip() or not _LIST_ITEM.match(nxt):
                    break
                items.append(nxt.strip())
            return "\n".join([source_line.strip(), *items]) if items else None
    return None


def with_excerpts(points: list[KeyPoint], plan_text: str | None) -> list[KeyPoint]:
    """Copies of the points with source_excerpt computed from the plan text (cleared when there is none)."""
    return [p.model_copy(update={"source_excerpt": source_excerpt(plan_text, p.source_line) if plan_text else None})
            for p in points]
