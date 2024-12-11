"""Dependency injection factories for FastAPI and workers."""

from collections.abc import AsyncGenerator

import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.pricing_api import PricingApiClient
from app.db.redis import get_redis_client
from app.db.session import async_session_factory
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository


async def get_session() -> AsyncGenerator[AsyncSession]:
    """Yield a transactional async database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_generation_repository() -> AsyncGenerator[GenerationRepository]:
    """Yield a generation repository bound to a DB session."""
    async with async_session_factory() as session:
        try:
            yield GenerationRepository(session)
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_cache_repository() -> AsyncGenerator[CacheRepository]:
    """Yield a cache repository bound to the Redis client."""
    client = await get_redis_client()
    yield CacheRepository(client)


_pricing_client: PricingApiClient | None = None


async def get_pricing_client() -> AsyncGenerator[PricingApiClient]:
    """Yield the shared pricing API client."""
    global _pricing_client
    if _pricing_client is None:
        _pricing_client = PricingApiClient()
    yield _pricing_client
