"""Tests for PriceListService business logic."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.models.enums import GenerationStatus
from app.models.price_list_generation import PriceListGeneration
from app.clients.redis_lock import RedisLock
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.price_list import (
    PriceListHtmlResult,
    PriceListProcessingResult,
    PriceListService,
)


class FakePublisher:
    """In-memory task publisher for tests."""

    def __init__(self) -> None:
        self.published: list[tuple[uuid.UUID, str, str]] = []

    async def publish_generation_task(
        self,
        task_id: uuid.UUID,
        hotel_id: str,
        program_id: str,
    ) -> None:
        self.published.append((task_id, hotel_id, program_id))


@pytest.fixture
def fake_publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def price_list_service(
    fake_redis: object,
    fake_publisher: FakePublisher,
) -> tuple[PriceListService, FakePublisher, CacheRepository]:
    cache_repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    generation_repo = AsyncMock(spec=GenerationRepository)
    service = PriceListService(
        cache_service=CacheService(cache_repo),
        cache_repo=cache_repo,
        generation_repo=generation_repo,
        task_publisher=fake_publisher,
        redis_lock=RedisLock(fake_redis),  # type: ignore[arg-type]
    )
    return service, fake_publisher, cache_repo


@pytest.mark.asyncio
async def test_get_price_list_cache_hit(
    price_list_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    service, publisher, cache_repo = price_list_service
    generated_at = datetime.now(UTC)
    await cache_repo.set_html("h1", "std", "<html>fresh</html>")
    await cache_repo.set_meta("h1", "std", generated_at, "t1")

    result = await service.get_price_list("h1", "std")
    assert isinstance(result, PriceListHtmlResult)
    assert result.cache_hit is True
    assert result.html == "<html>fresh</html>"
    assert publisher.published == []


@pytest.mark.asyncio
async def test_get_price_list_stale_triggers_refresh(
    price_list_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    service, publisher, cache_repo = price_list_service
    service._generation_repo.is_processing = AsyncMock(return_value=False)  # type: ignore[method-assign]
    service._generation_repo.create_or_reset = AsyncMock(  # type: ignore[method-assign]
        return_value=PriceListGeneration(
            id=uuid.uuid4(),
            hotel_id="h1",
            program_id="std",
            status=GenerationStatus.PENDING,
        )
    )

    stale_at = datetime.now(UTC) - timedelta(seconds=settings.stale_after_seconds + 10)
    await cache_repo.set_html("h1", "std", "<html>stale</html>")
    await cache_repo.set_meta("h1", "std", stale_at, "t1")

    result = await service.get_price_list("h1", "std")
    assert isinstance(result, PriceListHtmlResult)
    assert result.cache_stale is True
    assert result.html == "<html>stale</html>"
    assert len(publisher.published) == 1


@pytest.mark.asyncio
async def test_get_price_list_miss_creates_task(
    price_list_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    service, publisher, _cache_repo = price_list_service
    task_id = uuid.uuid4()
    service._generation_repo.is_processing = AsyncMock(return_value=False)  # type: ignore[method-assign]
    service._generation_repo.create_or_reset = AsyncMock(  # type: ignore[method-assign]
        return_value=PriceListGeneration(
            id=task_id,
            hotel_id="h1",
            program_id="std",
            status=GenerationStatus.PENDING,
        )
    )

    result = await service.get_price_list("h1", "std")
    assert isinstance(result, PriceListProcessingResult)
    assert len(publisher.published) == 1
    assert publisher.published[0][0] == task_id
