"""Price list HTML cache service."""

from datetime import UTC, datetime

from app.core.config import settings
from app.repositories.cache_repository import CacheRepository
from app.services.dto import CacheLookupResult


class CacheService:
    """Business logic for reading and writing cached price list HTML."""

    def __init__(self, cache_repo: CacheRepository) -> None:
        self._cache_repo = cache_repo
        self._stale_after_seconds = settings.stale_after_seconds

    def is_stale(self, generated_at: datetime) -> bool:
        """Return True if the generation timestamp exceeds the stale threshold."""
        now = datetime.now(UTC)
        if generated_at.tzinfo is None:
            generated_at = generated_at.replace(tzinfo=UTC)
        age_seconds = (now - generated_at).total_seconds()
        return age_seconds > self._stale_after_seconds

    async def get_cached_price_list(
        self,
        hotel_id: str,
        program_id: str,
    ) -> CacheLookupResult:
        """Look up cached HTML and determine freshness."""
        html = await self._cache_repo.get_html(hotel_id, program_id)
        if html is None:
            return CacheLookupResult(
                html=None,
                generated_at=None,
                cache_hit=False,
                cache_stale=False,
            )

        meta = await self._cache_repo.get_meta(hotel_id, program_id)
        generated_at: datetime | None = None
        if meta and "generated_at" in meta:
            generated_at = datetime.fromisoformat(meta["generated_at"])

        stale = generated_at is not None and self.is_stale(generated_at)
        return CacheLookupResult(
            html=html,
            generated_at=generated_at,
            cache_hit=not stale,
            cache_stale=stale,
        )

    async def store_price_list(
        self,
        hotel_id: str,
        program_id: str,
        html: str,
        generated_at: datetime,
        task_id: str,
    ) -> None:
        """Persist HTML and metadata in Redis."""
        await self._cache_repo.set_html(hotel_id, program_id, html)
        await self._cache_repo.set_meta(hotel_id, program_id, generated_at, task_id)
