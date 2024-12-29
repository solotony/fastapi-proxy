"""Tests for concurrent access deduplication."""

import asyncio
import uuid
from unittest.mock import AsyncMock

import pytest

from app.clients.redis_lock import RedisLock
from app.models.enums import GenerationStatus
from app.models.price_list_generation import PriceListGeneration
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.price_list import PriceListService


class CountingPublisher:
    """Thread-safe in-memory publisher for concurrency tests."""

    def __init__(self) -> None:
        self.published: list[tuple[uuid.UUID, str, str]] = []
        self._lock = asyncio.Lock()

    async def publish_generation_task(
        self,
        task_id: uuid.UUID,
        hotel_id: str,
        program_id: str,
    ) -> None:
        async with self._lock:
            self.published.append((task_id, hotel_id, program_id))


@pytest.fixture
def concurrent_service(fake_redis: object) -> tuple[PriceListService, CountingPublisher]:
    """Service configured for cache-miss concurrent access tests."""
    publisher = CountingPublisher()
    cache_repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    generation_repo = AsyncMock(spec=GenerationRepository)
    generation_repo.is_processing = AsyncMock(return_value=False)

    task_id = uuid.uuid4()

    async def create_or_reset(hotel_id: str, program_id: str) -> PriceListGeneration:
        return PriceListGeneration(
            id=task_id,
            hotel_id=hotel_id,
            program_id=program_id,
            status=GenerationStatus.PENDING,
        )

    generation_repo.create_or_reset = AsyncMock(side_effect=create_or_reset)
    generation_repo.get_by_hotel_program = AsyncMock(return_value=None)

    service = PriceListService(
        cache_service=CacheService(cache_repo),
        cache_repo=cache_repo,
        generation_repo=generation_repo,
        task_publisher=publisher,
        redis_lock=RedisLock(fake_redis),  # type: ignore[arg-type]
    )
    return service, publisher


@pytest.mark.asyncio
async def test_concurrent_cache_miss_publishes_once(
    concurrent_service: tuple[PriceListService, CountingPublisher],
) -> None:
    """100 parallel requests for the same missing price list must enqueue one task."""
    service, publisher = concurrent_service

    await asyncio.gather(*[service.get_price_list("hotel-c", "standard") for _ in range(100)])

    assert len(publisher.published) == 1


@pytest.mark.asyncio
async def test_concurrent_create_task_deduplicated(
    concurrent_service: tuple[PriceListService, CountingPublisher],
) -> None:
    """100 parallel POST-equivalent create calls must publish only one task."""
    service, publisher = concurrent_service

    await asyncio.gather(
        *[service.create_generation_task("hotel-c", "standard") for _ in range(100)]
    )

    assert len(publisher.published) == 1
