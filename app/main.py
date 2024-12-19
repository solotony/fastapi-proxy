"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.middleware import RequestContextMiddleware
from app.api.routes.health import router as health_router
from app.api.routes.invalidate import router as invalidate_router
from app.api.routes.metrics import router as metrics_router
from app.api.routes.price_lists import router as price_lists_router
from app.clients.pricing_api import PricingApiClient
from app.clients.rabbitmq import RabbitMQTaskPublisher, connect_rabbitmq
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.redis import close_redis_client

_pricing_client: PricingApiClient | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown hooks."""
    global _pricing_client
    setup_logging()

    connection, channel = await connect_rabbitmq()
    app.state.rabbitmq_connection = connection
    app.state.rabbitmq_channel = channel
    app.state.task_publisher = RabbitMQTaskPublisher(channel, queue_name=settings.rabbitmq_queue)

    _pricing_client = PricingApiClient()
    yield

    if _pricing_client is not None:
        await _pricing_client.close()
    await connection.close()
    await close_redis_client()


app = FastAPI(
    title="Price List Generator",
    description="Hotel price list generation service",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.include_router(health_router)
app.include_router(price_lists_router)
app.include_router(invalidate_router)
app.include_router(metrics_router)
