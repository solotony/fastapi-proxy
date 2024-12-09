"""Domain enumerations."""

import enum


class GenerationStatus(str, enum.Enum):
    """Lifecycle status of a price list generation task."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
