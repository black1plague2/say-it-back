"""Fakes for the LLM so unit tests never touch the network."""
from __future__ import annotations


class FakeLLM:
    """structured(): pops queued responses (objects or callables); text(): same with strings."""

    def __init__(self, structured=None, text=None):
        self._structured = list(structured or [])
        self._text = list(text or [])
        self.calls: list[tuple[str, str]] = []

    def structured(self, schema, prompt, system=None):
        self.calls.append(("structured", prompt))
        item = self._structured.pop(0)
        return item(prompt) if callable(item) else item

    def text(self, prompt, system=None):
        self.calls.append(("text", prompt))
        item = self._text.pop(0)
        return item(prompt) if callable(item) else item
