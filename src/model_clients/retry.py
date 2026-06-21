from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def with_retries(call: Callable[[], T], attempts: int = 3, delay_seconds: float = 2.0) -> T:
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:
            last_error = exc
            if attempt == attempts or not is_transient(exc):
                raise
            time.sleep(delay_seconds * attempt)
    raise last_error or RuntimeError("Retry failed without an exception")


def is_transient(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(
        marker in text
        for marker in [
            "connection",
            "connecterror",
            "timeout",
            "timed out",
            "temporarily",
            "rate limit",
            "429",
            "503",
            "502",
            "504",
            "getaddrinfo",
        ]
    )
