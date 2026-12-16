"""Bounded in-process session memory with explicit expiry and deletion."""

from collections import OrderedDict
from collections.abc import Callable
from copy import deepcopy
import math
from threading import RLock
from time import monotonic


class SessionMemory:
    """Create one per session. Reads return copies and never extend the TTL."""

    def __init__(self, *, capacity: int = 100, ttl: float = 900, clock: Callable[[], float] = monotonic):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer.")
        if not math.isfinite(ttl) or ttl <= 0:
            raise ValueError("ttl must be positive and finite.")
        self._capacity = capacity
        self._ttl = ttl
        self._clock = clock
        self._entries = OrderedDict()
        self._lock = RLock()

    def _expire(self, now: float) -> None:
        # Fixed TTL means expiration follows insertion order.
        while self._entries:
            expiry, _ = next(iter(self._entries.values()))
            if expiry > now:
                break
            self._entries.popitem(last=False)

    def put(self, key: str, value: object) -> None:
        snapshot = deepcopy(value)
        with self._lock:
            now = self._clock()
            self._expire(now)
            self._entries.pop(key, None)
            self._entries[key] = (now + self._ttl, snapshot)
            if len(self._entries) > self._capacity:
                self._entries.popitem(last=False)

    def get(self, key: str, default: object = None) -> object:
        with self._lock:
            self._expire(self._clock())
            if key not in self._entries:
                return default
            return deepcopy(self._entries[key][1])

    def forget(self, key: str) -> None:
        with self._lock:
            self._entries.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
