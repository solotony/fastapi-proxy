"""Redis repository for HTML cache and processing flags."""

import json
from datetime import datetime
from typing import Any

import redis.asyncio as redis

from app.core.config import settings
from app.repositories import keys


class CacheRepository:
    """Data access for cached HTML and generation metadata in Redis."""

    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client
        self._html_ttl = settings.redis_html_ttl_seconds
        self._processing_ttl = settings.redis_processing_ttl_seconds

    async def get_html(self, hotel_id: str, program_id: str) -> str | None:
        """Return cached HTML or None if missing."""
        return await self._redis.get(keys.html_key(hotel_id, program_id))

    async def set_html(self, hotel_id: str, program_id: str, html: str) -> None:
        """Store HTML with configured TTL."""
        await self._redis.set(keys.html_key(hotel_id, program_id), html, ex=self._html_ttl)

    async def get_meta(self, hotel_id: str, program_id: str) -> dict[str, Any] | None:
        """Return cache metadata JSON or None if missing."""
        raw = await self._redis.get(keys.meta_key(hotel_id, program_id))
        if raw is None:
            return None
        return json.loads(raw)

    async def set_meta(
        self,
        hotel_id: str,
        program_id: str,
        generated_at: datetime,
        task_id: str,
    ) -> None:
        """Store cache metadata with configured TTL."""
        payload = {
            "generated_at": generated_at.isoformat(),
            "task_id": task_id,
        }
        await self._redis.set(
            keys.meta_key(hotel_id, program_id),
            json.dumps(payload),
            ex=self._html_ttl,
        )

    async def is_processing(self, hotel_id: str, program_id: str) -> bool:
        """Return True if a generation flag exists in Redis."""
        return bool(await self._redis.exists(keys.processing_key(hotel_id, program_id)))

    async def set_processing(self, hotel_id: str, program_id: str) -> None:
        """Mark price list as being generated."""
        await self._redis.set(
            keys.processing_key(hotel_id, program_id),
            "1",
            ex=self._processing_ttl,
        )

    async def clear_processing(self, hotel_id: str, program_id: str) -> None:
        """Remove the generation-in-progress flag."""
        await self._redis.delete(keys.processing_key(hotel_id, program_id))

    async def delete_price_list(self, hotel_id: str, program_id: str) -> int:
        """Delete all Redis keys for a specific price list."""
        key_list = [
            keys.html_key(hotel_id, program_id),
            keys.meta_key(hotel_id, program_id),
            keys.processing_key(hotel_id, program_id),
        ]
        return await self._redis.delete(*key_list)

    async def delete_by_hotel(self, hotel_id: str) -> int:
        """Delete all cache keys for a hotel."""
        return await self._delete_by_pattern(keys.hotel_pattern(hotel_id))

    async def delete_by_program(self, program_id: str) -> int:
        """Delete all cache keys for a program across hotels."""
        return await self._delete_by_pattern(keys.program_pattern(program_id))

    async def delete_all(self) -> int:
        """Delete all price list cache keys."""
        return await self._delete_by_pattern(keys.all_price_list_pattern())

    async def _delete_by_pattern(self, pattern: str) -> int:
        """Scan and delete keys matching a pattern."""
        deleted = 0
        async for key in self._redis.scan_iter(match=pattern):
            deleted += await self._redis.delete(key)
        return deleted
