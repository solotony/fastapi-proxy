"""Integration tests for Redis cache repository."""

from datetime import UTC, datetime

import pytest

from app.repositories.cache_repository import CacheRepository


@pytest.mark.asyncio
async def test_set_and_get_html(fake_redis: object) -> None:
    repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    await repo.set_html("hotel1", "standard", "<html>test</html>")
    html = await repo.get_html("hotel1", "standard")
    assert html == "<html>test</html>"


@pytest.mark.asyncio
async def test_set_and_get_meta(fake_redis: object) -> None:
    repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    generated_at = datetime(2026, 1, 1, tzinfo=UTC)
    await repo.set_meta("hotel1", "standard", generated_at, "task-123")
    meta = await repo.get_meta("hotel1", "standard")
    assert meta is not None
    assert meta["task_id"] == "task-123"
    assert "generated_at" in meta


@pytest.mark.asyncio
async def test_processing_flag(fake_redis: object) -> None:
    repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    assert await repo.is_processing("hotel1", "standard") is False
    await repo.set_processing("hotel1", "standard")
    assert await repo.is_processing("hotel1", "standard") is True
    await repo.clear_processing("hotel1", "standard")
    assert await repo.is_processing("hotel1", "standard") is False


@pytest.mark.asyncio
async def test_delete_price_list(fake_redis: object) -> None:
    repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    await repo.set_html("hotel1", "standard", "<html></html>")
    await repo.set_processing("hotel1", "standard")
    deleted = await repo.delete_price_list("hotel1", "standard")
    assert deleted >= 1
    assert await repo.get_html("hotel1", "standard") is None
    assert await repo.is_processing("hotel1", "standard") is False
