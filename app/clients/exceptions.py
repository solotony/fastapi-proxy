"""External API client exceptions."""


class ExternalApiError(Exception):
    """Raised when the external pricing API call fails after all retries."""

    def __init__(self, message: str, retry_count: int = 0) -> None:
        super().__init__(message)
        self.retry_count = retry_count
