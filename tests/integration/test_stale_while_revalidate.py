"""Integration tests for stale-while-revalidate strategy."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.clients.redis_lock import RedisLock
from app.core.config import settings
from app.models.enums import GenerationStatus
from app.models.price_list_generation import PriceListGeneration
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.price_list import PriceListHtmlResult, PriceListService


class FakePublisher:
    """In-memory task publisher for SWR tests."""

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
def swr_service(fake_redis: object) -> tuple[PriceListService, FakePublisher, CacheRepository]:
    """Build a PriceListService with real Redis cache and fake publisher."""
    publisher = FakePublisher()
    cache_repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    generation_repo = AsyncMock(spec=GenerationRepository)
    generation_repo.is_processing = AsyncMock(return_value=False)
    generation_repo.create_or_reset = AsyncMock(
        return_value=PriceListGeneration(
            id=uuid.uuid4(),
            hotel_id="hotel-swr",
            program_id="standard",
            status=GenerationStatus.PENDING,
        )
    )
    service = PriceListService(
        cache_service=CacheService(cache_repo),
        cache_repo=cache_repo,
        generation_repo=generation_repo,
        task_publisher=publisher,
        redis_lock=RedisLock(fake_redis),  # type: ignore[arg-type]
    )
    return service, publisher, cache_repo


@pytest.mark.asyncio
async def test_stale_html_returned_with_200(
    swr_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    """Stale cache must return HTML immediately with HTTP-semantic 200 result."""
    service, _publisher, cache_repo = swr_service
    stale_at = datetime.now(UTC) - timedelta(seconds=settings.stale_after_seconds + 3600)
    await cache_repo.set_html("hotel-swr", "standard", "<html>stale-content</html>")
    await cache_repo.set_meta("hotel-swr", "standard", stale_at, "old-task")

    result = await service.get_price_list("hotel-swr", "standard")
    assert isinstance(result, PriceListHtmlResult)
    assert result.html == "<html>stale-content</html>"
    assert result.cache_stale is True
    assert result.cache_hit is False


@pytest.mark.asyncio
async def test_stale_html_triggers_background_refresh(
    swr_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    """Stale cache must enqueue exactly one background refresh task."""
    service, publisher, _cache_repo = swr_service
    stale_at = datetime.now(UTC) - timedelta(seconds=settings.stale_after_seconds + 3600)
    await service._cache_repo.set_html("hotel-swr", "standard", "<html>stale</html>")
    await service._cache_repo.set_meta("hotel-swr", "standard", stale_at, "old-task")

    await service.get_price_list("hotel-swr", "standard")
    assert len(publisher.published) == 1
    assert publisher.published[0][1] == "hotel-swr"
    assert publisher.published[0][2] == "standard"


@pytest.mark.asyncio
async def test_fresh_html_does_not_trigger_refresh(
    swr_service: tuple[PriceListService, FakePublisher, CacheRepository],
) -> None:
    """Fresh cache must not enqueue a refresh task."""
    service, publisher, cache_repo = swr_service
    fresh_at = datetime.now(UTC) - timedelta(hours=1)
    await cache_repo.set_html("hotel-swr", "standard", "<html>fresh</html>")
    await cache_repo.set_meta("hotel-swr", "standard", fresh_at, "task-fresh")

    result = await service.get_price_list("hotel-swr", "standard")
    assert isinstance(result, PriceListHtmlResult)
    assert result.cache_hit is True
    assert publisher.published == []
