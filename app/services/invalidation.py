"""Cache invalidation service."""

from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository


class InvalidationService:
    """Handles cache invalidation across Redis and PostgreSQL."""

    def __init__(
        self,
        cache_repo: CacheRepository,
        generation_repo: GenerationRepository,
    ) -> None:
        self._cache_repo = cache_repo
        self._generation_repo = generation_repo

    async def invalidate(
        self,
        *,
        hotel_id: str | None = None,
        program_id: str | None = None,
        invalidate_all: bool = False,
    ) -> int:
        """Invalidate cache entries based on the provided scope.

        Modes:
        - ``invalidate_all=True``: full cache reset
        - ``hotel_id`` + ``program_id``: specific price list
        - ``hotel_id`` only: all programs for a hotel
        - ``program_id`` only: all hotels for a program
        """
        if invalidate_all:
            deleted = await self._cache_repo.delete_all()
            return deleted

        if hotel_id and program_id:
            deleted = await self._cache_repo.delete_price_list(hotel_id, program_id)
            await self._generation_repo.reset_status(hotel_id, program_id)
            return deleted

        if hotel_id:
            return await self._cache_repo.delete_by_hotel(hotel_id)

        if program_id:
            return await self._cache_repo.delete_by_program(program_id)

        return 0
