from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def with_retries(call: Callable[[], T], attempts: int = 3, delay_seconds: float = 2.0) -> T:
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:
            last_error = exc
            transient = is_transient(exc)
            logger.warning(
                "Attempt %d/%d failed transient=%s error_type=%s error=%s",
                attempt,
                attempts,
                transient,
                type(exc).__name__,
                exc,
            )
            if attempt == attempts or not transient:
                raise
            sleep_secs = delay_seconds * attempt
            logger.info("Retrying in %.1fs", sleep_secs)
            time.sleep(sleep_secs)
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
