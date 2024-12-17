"""Tests for CacheService stale detection."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.repositories.cache_repository import CacheRepository
from app.services.cache import CacheService


@pytest.fixture
def cache_service(fake_redis: object) -> CacheService:
    return CacheService(CacheRepository(fake_redis))  # type: ignore[arg-type]


def test_is_stale_after_threshold(cache_service: CacheService) -> None:
    old = datetime.now(UTC) - timedelta(seconds=settings.stale_after_seconds + 1)
    assert cache_service.is_stale(old) is True


def test_is_fresh_within_threshold(cache_service: CacheService) -> None:
    recent = datetime.now(UTC) - timedelta(hours=1)
    assert cache_service.is_stale(recent) is False


@pytest.mark.asyncio
async def test_get_cached_price_list_miss(cache_service: CacheService) -> None:
    result = await cache_service.get_cached_price_list("h1", "std")
    assert result.is_miss
    assert result.cache_hit is False


@pytest.mark.asyncio
async def test_get_cached_price_list_fresh_hit(cache_service: CacheService) -> None:
    repo = cache_service._cache_repo
    generated_at = datetime.now(UTC)
    await repo.set_html("h1", "std", "<html>ok</html>")
    await repo.set_meta("h1", "std", generated_at, "task-1")

    result = await cache_service.get_cached_price_list("h1", "std")
    assert result.html == "<html>ok</html>"
    assert result.cache_hit is True
    assert result.cache_stale is False


@pytest.mark.asyncio
async def test_get_cached_price_list_stale_hit(cache_service: CacheService) -> None:
    repo = cache_service._cache_repo
    generated_at = datetime.now(UTC) - timedelta(seconds=settings.stale_after_seconds + 60)
    await repo.set_html("h1", "std", "<html>stale</html>")
    await repo.set_meta("h1", "std", generated_at, "task-1")

    result = await cache_service.get_cached_price_list("h1", "std")
    assert result.html == "<html>stale</html>"
    assert result.cache_hit is False
    assert result.cache_stale is True
