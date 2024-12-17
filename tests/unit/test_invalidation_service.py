"""Tests for InvalidationService."""

from unittest.mock import AsyncMock

import pytest

from app.services.invalidation import InvalidationService


@pytest.mark.asyncio
async def test_invalidate_specific_price_list() -> None:
    cache_repo = AsyncMock()
    cache_repo.delete_price_list = AsyncMock(return_value=3)
    generation_repo = AsyncMock()
    service = InvalidationService(cache_repo, generation_repo)

    deleted = await service.invalidate(hotel_id="h1", program_id="std")
    assert deleted == 3
    generation_repo.reset_status.assert_awaited_once_with("h1", "std")


@pytest.mark.asyncio
async def test_invalidate_all() -> None:
    cache_repo = AsyncMock()
    cache_repo.delete_all = AsyncMock(return_value=10)
    generation_repo = AsyncMock()
    service = InvalidationService(cache_repo, generation_repo)

    deleted = await service.invalidate(invalidate_all=True)
    assert deleted == 10
