"""In-memory session store with a TTL and a cap. Nothing is written to disk."""
from __future__ import annotations

import secrets
import threading
import time
from typing import Any, Callable


class StoreFull(Exception):
    pass


class SessionStore:
    def __init__(self, ttl: float = 1800, cap: int = 200, clock: Callable[[], float] = time.time):
        self.ttl, self.cap, self.clock = ttl, cap, clock
        self._d: dict[str, list] = {}  # id -> [obj, last_touched]
        self._lock = threading.Lock()

    def _purge(self):
        now = self.clock()
        for k in [k for k, v in self._d.items() if now - v[1] > self.ttl]:
            del self._d[k]

    def add(self, obj: Any) -> str:
        with self._lock:
            self._purge()
            if len(self._d) >= self.cap:
                raise StoreFull("Too many active sessions; try again in a few minutes.")
            sid = secrets.token_urlsafe(12)
            self._d[sid] = [obj, self.clock()]
            return sid

    def get(self, sid: str) -> Any | None:
        with self._lock:
            self._purge()
            e = self._d.get(sid)
            if not e:
                return None
            e[1] = self.clock()
            return e[0]

    def __len__(self):
        with self._lock:
            self._purge()
            return len(self._d)
