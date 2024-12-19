"""Dependency injection factories for FastAPI and workers."""

from collections.abc import AsyncGenerator

import redis.asyncio as redis
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.pricing_api import PricingApiClient
from app.clients.rabbitmq import RabbitMQTaskPublisher
from app.clients.redis_lock import RedisLock
from app.db.redis import get_redis_client
from app.db.session import async_session_factory
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.invalidation import InvalidationService
from app.services.price_list import PriceListService


async def get_session() -> AsyncGenerator[AsyncSession]:
    """Yield a transactional async database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_cache_repository() -> AsyncGenerator[CacheRepository]:
    """Yield a cache repository bound to the Redis client."""
    client = await get_redis_client()
    yield CacheRepository(client)


async def get_redis_lock() -> AsyncGenerator[RedisLock]:
    """Yield a Redis distributed lock helper."""
    client = await get_redis_client()
    yield RedisLock(client)


def get_task_publisher(request: Request) -> RabbitMQTaskPublisher:
    """Return the RabbitMQ task publisher from application state."""
    return request.app.state.task_publisher


async def get_price_list_service(
    request: Request,
    session: AsyncSession = Depends(get_session),
    cache_repo: CacheRepository = Depends(get_cache_repository),
    redis_lock: RedisLock = Depends(get_redis_lock),
) -> AsyncGenerator[PriceListService]:
    """Yield a fully wired PriceListService for the current request."""
    publisher = get_task_publisher(request)
    yield PriceListService(
        cache_service=CacheService(cache_repo),
        cache_repo=cache_repo,
        generation_repo=GenerationRepository(session),
        task_publisher=publisher,
        redis_lock=redis_lock,
    )


async def get_invalidation_service(
    session: AsyncSession = Depends(get_session),
    cache_repo: CacheRepository = Depends(get_cache_repository),
) -> AsyncGenerator[InvalidationService]:
    """Yield an InvalidationService for the current request."""
    yield InvalidationService(
        cache_repo=cache_repo,
        generation_repo=GenerationRepository(session),
    )


_pricing_client: PricingApiClient | None = None


async def get_pricing_client() -> AsyncGenerator[PricingApiClient]:
    """Yield the shared pricing API client."""
    global _pricing_client
    if _pricing_client is None:
        _pricing_client = PricingApiClient()
    yield _pricing_client


async def get_redis() -> AsyncGenerator[redis.Redis]:
    """Yield the shared Redis client."""
    yield await get_redis_client()
