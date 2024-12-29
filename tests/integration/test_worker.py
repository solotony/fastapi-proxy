"""Integration tests for the generation worker handler."""

import json
import uuid
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.enums import GenerationStatus
from app.schemas.pricing import PricePeriod
from app.workers.handler import GenerationTaskHandler

SAMPLE_PRICING = {
    "101_standard": [
        PricePeriod(
            date_from=date(2026, 7, 1),
            date_to=date(2026, 7, 7),
            whole=100,
            place=70,
            extra=20,
            child=50,
        )
    ],
}


def _make_message(task_id: uuid.UUID, hotel_id: str, program_id: str) -> AsyncMock:
    message = AsyncMock()
    message.body = json.dumps(
        {
            "task_id": str(task_id),
            "hotel_id": hotel_id,
            "program_id": program_id,
        }
    ).encode()
    message.ack = AsyncMock()
    return message


@pytest.mark.asyncio
async def test_handler_success_pipeline(fake_redis: object, monkeypatch: pytest.MonkeyPatch) -> None:
    """Worker handler must fetch, render, cache HTML and mark task completed."""
    task_id = uuid.uuid4()
    hotel_id = "hotel-worker"
    program_id = "standard"

    monkeypatch.setattr(
        "app.workers.handler.get_redis_client",
        AsyncMock(return_value=fake_redis),
    )

    mock_pricing = AsyncMock()
    mock_pricing.fetch_hotel_prices = AsyncMock(return_value=(SAMPLE_PRICING, 0, 0.05))

    mock_repo = AsyncMock()
    mock_repo.set_processing = AsyncMock()
    mock_repo.save_raw_json = AsyncMock()
    mock_repo.mark_completed = AsyncMock()

    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=None)

    session_factory = MagicMock(return_value=mock_session)

    with patch("app.workers.handler.GenerationRepository", return_value=mock_repo):
        handler = GenerationTaskHandler(
            session_factory=session_factory,
            pricing_client=mock_pricing,
            renderer=MagicMock(render=MagicMock(return_value="<html>generated</html>")),
        )
        message = _make_message(task_id, hotel_id, program_id)
        await handler.handle(message)

    mock_pricing.fetch_hotel_prices.assert_awaited_once_with(hotel_id)
    mock_repo.mark_completed.assert_awaited_once()
    message.ack.assert_awaited_once()

    from app.repositories.cache_repository import CacheRepository

    cache_repo = CacheRepository(fake_redis)  # type: ignore[arg-type]
    html = await cache_repo.get_html(hotel_id, program_id)
    assert html == "<html>generated</html>"


@pytest.mark.asyncio
async def test_handler_marks_failed_on_api_error(
    fake_redis: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Worker handler must mark task as failed when pricing API fails."""
    task_id = uuid.uuid4()

    monkeypatch.setattr(
        "app.workers.handler.get_redis_client",
        AsyncMock(return_value=fake_redis),
    )

    mock_pricing = AsyncMock()
    from app.clients.exceptions import ExternalApiError

    mock_pricing.fetch_hotel_prices = AsyncMock(
        side_effect=ExternalApiError("API down", retry_count=2),
    )

    mock_repo = AsyncMock()
    mock_repo.set_processing = AsyncMock()
    mock_repo.mark_failed = AsyncMock()

    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=None)

    session_factory = MagicMock(return_value=mock_session)

    with patch("app.workers.handler.GenerationRepository", return_value=mock_repo):
        handler = GenerationTaskHandler(
            session_factory=session_factory,
            pricing_client=mock_pricing,
            renderer=MagicMock(),
        )
        message = _make_message(task_id, "h1", "standard")
        await handler.handle(message)

    mock_repo.mark_failed.assert_awaited_once()
    message.ack.assert_awaited_once()
