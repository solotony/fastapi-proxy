"""Cache lookup result types."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CacheLookupResult:
    """Result of a cache lookup for a price list."""

    html: str | None
    generated_at: datetime | None
    cache_hit: bool
    cache_stale: bool

    @property
    def is_miss(self) -> bool:
        """Return True when no cached HTML exists."""
        return self.html is None
