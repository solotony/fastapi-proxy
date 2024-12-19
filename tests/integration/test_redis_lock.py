"""Tests for Redis distributed lock."""

import asyncio

import pytest

from app.clients.redis_lock import RedisLock


@pytest.mark.asyncio
async def test_lock_exclusive_access(fake_redis: object) -> None:
    lock = RedisLock(fake_redis)  # type: ignore[arg-type]
    acquired_flags: list[bool] = []

    async def try_acquire() -> None:
        async with lock.acquire("h1", "std") as acquired:
            acquired_flags.append(acquired)
            if acquired:
                await asyncio.sleep(0.05)

    await asyncio.gather(try_acquire(), try_acquire())
    assert acquired_flags.count(True) == 1
    assert acquired_flags.count(False) == 1


@pytest.mark.asyncio
async def test_lock_released_after_context(fake_redis: object) -> None:
    lock = RedisLock(fake_redis)  # type: ignore[arg-type]

    async with lock.acquire("h1", "std") as acquired:
        assert acquired is True

    async with lock.acquire("h1", "std") as acquired_again:
        assert acquired_again is True
