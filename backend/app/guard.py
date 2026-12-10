"""Abuse guards for a public, unauthenticated service that spends the owner's model credits:
the client IP, per-IP limits, a process-wide circuit breaker on model calls, and security headers."""
from __future__ import annotations

import os
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

HOUR = 3600
EXTRACT_PER_HOUR = 10
SESSIONS_PER_HOUR = 20
TURNS_PER_HOUR = 120
DEFAULT_MAX_CALLS = 1500
DAY = 24 * HOUR
DEFAULT_MAX_CALLS_PER_DAY = 4000

BUSY_MESSAGE = "The live app is resting for a bit. The sample session and the evaluation still work."

CSP = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com 'unsafe-inline'; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; media-src 'self' blob:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "microphone=(self), camera=()",
}


class ModelBusy(Exception):
    """The hourly cap on model calls is used up."""


class RateLimiter:
    """At most `limit` hits per `window` seconds per key. In memory, per process."""

    def __init__(self, limit: int, window: float, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self.clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self._hits) > 2000:  # keep the dict bounded
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    self._hits.pop(k, None)
            return True

    def clear(self):
        with self._lock:
            self._hits.clear()


def _env_cap(name: str = "MAX_MODEL_CALLS_PER_HOUR", default: int = DEFAULT_MAX_CALLS) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _env_daily_cap() -> int:
    return _env_cap("MAX_MODEL_CALLS_PER_DAY", DEFAULT_MAX_CALLS_PER_DAY)


class CircuitBreaker:
    """Counts every model call in a rolling window. Once `cap` calls are inside the window, further calls
    raise ModelBusy until old ones age out."""

    def __init__(self, cap: int | None = None, window: float = HOUR, clock=time.monotonic):
        self.cap = _env_cap() if cap is None else cap
        self.window, self.clock = window, clock
        self._calls: deque = deque()
        self._lock = threading.Lock()

    def _trim(self, now: float):
        while self._calls and now - self._calls[0] > self.window:
            self._calls.popleft()

    @property
    def count(self) -> int:
        with self._lock:
            self._trim(self.clock())
            return len(self._calls)

    @property
    def open(self) -> bool:
        return self.count >= self.cap

    def record(self):
        """Call once before each model call."""
        now = self.clock()
        with self._lock:
            self._trim(now)
            if len(self._calls) >= self.cap:
                raise ModelBusy()
            self._calls.append(now)

    def clear(self):
        with self._lock:
            self._calls.clear()


breaker = CircuitBreaker()  # rolling hour
daily_breaker = CircuitBreaker(cap=_env_daily_cap(), window=DAY)  # rolling 24 h: bounds the worst-case daily spend
_record_lock = threading.Lock()


def model_busy() -> bool:
    return breaker.open or daily_breaker.open


def record_model_call():
    """Call once before each model call. Counts it against the hourly and the daily cap, or raises ModelBusy
    (and counts nothing) if either is used up."""
    with _record_lock:
        if model_busy():
            raise ModelBusy()
        breaker.record()
        daily_breaker.record()
extract_limit = RateLimiter(EXTRACT_PER_HOUR, HOUR)
session_limit = RateLimiter(SESSIONS_PER_HOUR, HOUR)
turn_limit = RateLimiter(TURNS_PER_HOUR, HOUR)


def reset():
    """Empty every limiter and the breaker, and re-read the cap from the environment (used by tests)."""
    breaker.cap = _env_cap()
    breaker.clear()
    daily_breaker.cap = _env_daily_cap()
    daily_breaker.clear()
    extract_limit.clear()
    session_limit.clear()
    turn_limit.clear()


def client_ip(request: Request) -> str:
    """The last X-Forwarded-For entry (the hop Google's front end appends; earlier ones can be forged),
    else the socket address."""
    xff = request.headers.get("x-forwarded-for", "")
    last = xff.split(",")[-1].strip()
    if last:
        return last
    return request.client.host if request.client else "unknown"


def _too_many(what: str):
    return HTTPException(429, f"Too many {what} from your network this hour. Please wait a while and try again, "
                              "or open the sample session.", headers={"Retry-After": str(HOUR)})


def limit_extract(request: Request):
    if model_busy():
        raise HTTPException(503, BUSY_MESSAGE)
    if not extract_limit.allow(client_ip(request)):
        raise _too_many("plan reads")


def limit_session_create(request: Request):
    if model_busy():
        raise HTTPException(503, BUSY_MESSAGE)
    if not session_limit.allow(client_ip(request)):
        raise _too_many("new sessions")


def limit_turn(request: Request):
    """Per IP cap on answers sent to /turn and /voice-turn (both share one count)."""
    if not turn_limit.allow(client_ip(request)):
        raise _too_many("answers")


def require_model():
    """Dependency for endpoints that call the model: a friendly 503 while the breaker is open."""
    if model_busy():
        raise HTTPException(503, BUSY_MESSAGE)
