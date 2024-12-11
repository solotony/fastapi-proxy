"""Tests for async retry with exponential backoff."""

import pytest

from app.utils.retry import RetryExhaustedError, retry_async

ATTEMPTS: list[int] = []


@pytest.mark.asyncio
async def test_retry_succeeds_on_second_attempt() -> None:
    ATTEMPTS.clear()

    async def flaky() -> str:
        ATTEMPTS.append(1)
        if len(ATTEMPTS) < 2:
            raise ConnectionError("temporary")
        return "ok"

    result, retry_count = await retry_async(
        flaky,
        max_attempts=3,
        backoff_seconds=[0.01, 0.02, 0.04],
        is_retryable=lambda exc: isinstance(exc, ConnectionError),
    )
    assert result == "ok"
    assert retry_count == 1
    assert len(ATTEMPTS) == 2


@pytest.mark.asyncio
async def test_retry_exhausted_raises() -> None:
    async def always_fail() -> str:
        raise ConnectionError("down")

    with pytest.raises(RetryExhaustedError):
        await retry_async(
            always_fail,
            max_attempts=3,
            backoff_seconds=[0.01, 0.02, 0.04],
            is_retryable=lambda exc: isinstance(exc, ConnectionError),
        )


@pytest.mark.asyncio
async def test_non_retryable_fails_immediately() -> None:
    call_count = 0

    async def fail() -> str:
        nonlocal call_count
        call_count += 1
        raise ValueError("bad request")

    with pytest.raises(RetryExhaustedError) as exc_info:
        await retry_async(
            fail,
            max_attempts=3,
            backoff_seconds=[0.01, 0.02, 0.04],
            is_retryable=lambda exc: isinstance(exc, ConnectionError),
        )
    assert call_count == 1
    assert exc_info.value.retry_count == 0
