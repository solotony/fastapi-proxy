"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.middleware import RequestContextMiddleware
from app.api.routes.health import router as health_router
from app.core.logging import setup_logging
from app.db.redis import close_redis_client


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown hooks."""
    setup_logging()
    yield
    await close_redis_client()


app = FastAPI(
    title="Price List Generator",
    description="Hotel price list generation service",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.include_router(health_router)
