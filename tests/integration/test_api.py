"""Integration tests for HTTP API endpoints."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.deps import get_invalidation_service, get_price_list_service
from app.main import app
from app.services.invalidation import InvalidationService
from app.services.price_list import (
    PriceListAcceptedResult,
    PriceListHtmlResult,
    PriceListProcessingResult,
    PriceListService,
)


@pytest.fixture
def mock_price_list_service() -> AsyncMock:
    return AsyncMock(spec=PriceListService)


@pytest.fixture
def mock_invalidation_service() -> AsyncMock:
    return AsyncMock(spec=InvalidationService)


@pytest.fixture
async def api_client(
    mock_price_list_service: AsyncMock,
    mock_invalidation_service: AsyncMock,
) -> AsyncClient:
    app.state.task_publisher = AsyncMock()
    app.state.rabbitmq_channel = None

    async def override_price_list_service() -> AsyncMock:
        yield mock_price_list_service

    async def override_invalidation_service() -> AsyncMock:
        yield mock_invalidation_service

    app.dependency_overrides[get_price_list_service] = override_price_list_service
    app.dependency_overrides[get_invalidation_service] = override_invalidation_service
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_health(api_client: AsyncClient) -> None:
    response = await api_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_post_price_lists(
    api_client: AsyncClient,
    mock_price_list_service: AsyncMock,
) -> None:
    task_id = uuid.uuid4()
    mock_price_list_service.create_generation_task = AsyncMock(
        return_value=PriceListAcceptedResult(kind="accepted", task_id=task_id),
    )
    response = await api_client.post(
        "/price-lists",
        json={"hotel_id": "h1", "program_id": "standard"},
    )
    assert response.status_code == 202
    assert response.json()["status"] == "accepted"
    assert response.json()["task_id"] == str(task_id)


@pytest.mark.asyncio
async def test_get_price_list_html(
    api_client: AsyncClient,
    mock_price_list_service: AsyncMock,
) -> None:
    mock_price_list_service.get_price_list = AsyncMock(
        return_value=PriceListHtmlResult(
            kind="html",
            html="<html>test</html>",
            cache_hit=True,
            cache_stale=False,
        ),
    )
    response = await api_client.get("/price-lists/h1/standard")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "test" in response.text
    assert response.headers["x-cache-hit"] == "true"


@pytest.mark.asyncio
async def test_get_price_list_processing(
    api_client: AsyncClient,
    mock_price_list_service: AsyncMock,
) -> None:
    mock_price_list_service.get_price_list = AsyncMock(
        return_value=PriceListProcessingResult(kind="processing"),
    )
    response = await api_client.get("/price-lists/h1/standard")
    assert response.status_code == 202
    assert response.json()["status"] == "processing"


@pytest.mark.asyncio
async def test_invalidate(
    api_client: AsyncClient,
    mock_invalidation_service: AsyncMock,
) -> None:
    mock_invalidation_service.invalidate = AsyncMock(return_value=5)
    response = await api_client.post(
        "/invalidate",
        json={"hotel_id": "h1", "program_id": "standard"},
    )
    assert response.status_code == 200
    assert response.json()["deleted_keys"] == 5


@pytest.mark.asyncio
async def test_metrics(api_client: AsyncClient) -> None:
    response = await api_client.get("/metrics")
    assert response.status_code == 200
    assert "requests_total" in response.text
