"""Redis distributed lock with token-based release."""

import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import redis.asyncio as redis

from app.core.config import settings
from app.repositories import keys

_RELEASE_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


class RedisLock:
    """Distributed lock using Redis SET NX EX and Lua compare-and-delete."""

    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client
        self._ttl = settings.redis_lock_ttl_seconds
        self._release_script = self._redis.register_script(_RELEASE_SCRIPT)

    @asynccontextmanager
    async def acquire(
        self,
        hotel_id: str,
        program_id: str,
    ) -> AsyncGenerator[bool]:
        """Attempt to acquire a lock; yields True if acquired, False otherwise."""
        lock_key = keys.lock_key(hotel_id, program_id)
        token = uuid.uuid4().hex
        acquired = await self._redis.set(lock_key, token, nx=True, ex=self._ttl)
        try:
            yield bool(acquired)
        finally:
            if acquired:
                await self._release_script(keys=[lock_key], args=[token])
