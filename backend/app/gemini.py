"""Single Gemini client factory (Vertex AI, ADC only, no API keys)."""
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import TypeVar

from pydantic import BaseModel

from . import guard

T = TypeVar("T", bound=BaseModel)

DEFAULT_PROJECT = None  # None: use the project from Application Default Credentials
TIMEOUT_MS = 30_000
HEDGE_S = 4.0  # if a call has not answered by then, send a second one and take whichever answers first
TURN_TIMEOUT_MS = 12_000  # per call during a session (grader and speaker); the speaker falls back to a template


def text_model() -> str:
    return os.environ.get("GEMINI_TEXT_MODEL", "gemini-3.5-flash")


_client = None
_client_lock = threading.Lock()


def get_client():
    """One shared client. Created under a lock: parallel first calls must not each build (and then drop) one,
    because a dropped client closes the connection pool the others were handed."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                from google import genai
                from google.genai import types

                _client = genai.Client(
                    vertexai=True,
                    project=os.environ.get("GOOGLE_CLOUD_PROJECT", DEFAULT_PROJECT),
                    location="global",
                    http_options=types.HttpOptions(timeout=TIMEOUT_MS),
                )
    return _client


class GeminiLLM:
    """The small interface the rest of the code uses: structured() and text()."""

    def __init__(self, model: str | None = None, retries: int = 1, timeout_ms: int | None = None,
                 hedge_s: float | None = None):
        self.model = model or text_model()
        self.retries = retries
        self.timeout_ms = timeout_ms  # per-request override of the client timeout
        self.hedge_s = hedge_s

    def with_timeout(self, timeout_ms: int, retries: int | None = None, hedge_s: float | None = HEDGE_S) -> "GeminiLLM":
        return GeminiLLM(self.model, self.retries if retries is None else retries, timeout_ms, hedge_s)

    def _http(self):
        from google.genai import types
        return types.HttpOptions(timeout=self.timeout_ms) if self.timeout_ms else None

    def _call(self, fn):
        if self.hedge_s and self.retries >= 1:
            return self._hedged(fn)
        return self._serial(fn)

    def _hedged(self, fn):
        """Live calls sometimes hang for about 10 s. Start a second call after hedge_s (or at once on an error)
        and return whichever answers first."""
        attempts = self.retries + 1
        pool = ThreadPoolExecutor(max_workers=attempts)
        last = None
        try:
            pending, launched = {pool.submit(fn)}, 1
            while pending:
                done, pending = wait(pending, timeout=self.hedge_s if launched < attempts else None,
                                     return_when=FIRST_COMPLETED)
                for f in done:
                    try:
                        return f.result()
                    except guard.ModelBusy:
                        raise
                    except Exception as e:
                        last = e
                if launched < attempts:
                    pending.add(pool.submit(fn))
                    launched += 1
            raise RuntimeError(f"Gemini call failed: {last}") from last
        finally:
            pool.shutdown(wait=False)

    def _serial(self, fn):
        last = None
        for attempt in range(self.retries + 1):
            try:
                return fn()
            except guard.ModelBusy:
                raise
            except Exception as e:  # network, timeout, bad JSON
                last = e
                if attempt < self.retries:
                    time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"Gemini call failed: {last}") from last

    def structured(self, schema: type[T], prompt: str, system: str | None = None) -> T:
        from google.genai import types

        def go():
            guard.record_model_call()
            r = get_client().models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0,
                    http_options=self._http(),
                    thinking_config=types.ThinkingConfig(thinking_level="LOW"),
                ),
            )
            if r.parsed is None:
                raise ValueError("empty structured response")
            return r.parsed

        return self._call(go)

    def text(self, prompt: str, system: str | None = None) -> str:
        from google.genai import types

        def go():
            guard.record_model_call()
            r = get_client().models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.3,
                    http_options=self._http(),
                    thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
                ),
            )
            if not r.text:
                raise ValueError("empty response")
            return r.text.strip()

        return self._call(go)
