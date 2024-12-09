"""Redis key builders for price list cache."""

HTML_PREFIX = "price_list:html"
META_PREFIX = "price_list:meta"
LOCK_PREFIX = "price_list:lock"
PROCESSING_PREFIX = "price_list:processing"


def html_key(hotel_id: str, program_id: str) -> str:
    """Redis key for cached HTML content."""
    return f"{HTML_PREFIX}:{hotel_id}:{program_id}"


def meta_key(hotel_id: str, program_id: str) -> str:
    """Redis key for cache metadata."""
    return f"{META_PREFIX}:{hotel_id}:{program_id}"


def lock_key(hotel_id: str, program_id: str) -> str:
    """Redis key for distributed lock."""
    return f"{LOCK_PREFIX}:{hotel_id}:{program_id}"


def processing_key(hotel_id: str, program_id: str) -> str:
    """Redis key indicating active generation."""
    return f"{PROCESSING_PREFIX}:{hotel_id}:{program_id}"


def hotel_pattern(hotel_id: str) -> str:
    """SCAN pattern for all keys belonging to a hotel."""
    return f"price_list:*:{hotel_id}:*"


def program_pattern(program_id: str) -> str:
    """SCAN pattern for all keys belonging to a program."""
    return f"price_list:*:*:{program_id}"


def all_price_list_pattern() -> str:
    """SCAN pattern for all price list keys."""
    return "price_list:*"
