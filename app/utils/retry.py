"""Async retry helper with exponential backoff."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class RetryExhaustedError(Exception):
    """Raised when all retry attempts are exhausted."""

    def __init__(self, cause: Exception, retry_count: int) -> None:
        super().__init__(str(cause))
        self.cause = cause
        self.retry_count = retry_count


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int,
    backoff_seconds: list[float],
    is_retryable: Callable[[Exception], bool],
) -> tuple[T, int]:
    """Execute an async operation with retries.

    Returns the result and the number of retries performed (0 on first success).
    """
    last_error: Exception | None = None
    retry_count = 0

    for attempt in range(max_attempts):
        try:
            result = await operation()
            return result, retry_count
        except Exception as exc:
            last_error = exc
            if not is_retryable(exc) or attempt >= max_attempts - 1:
                raise RetryExhaustedError(exc, retry_count) from exc

            delay_index = min(attempt, len(backoff_seconds) - 1)
            await asyncio.sleep(backoff_seconds[delay_index])
            retry_count += 1

    assert last_error is not None
    raise RetryExhaustedError(last_error, retry_count) from last_error
