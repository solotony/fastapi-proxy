"""Prometheus metrics definitions."""

from prometheus_client import Counter, Gauge, Histogram

REQUESTS_TOTAL = Counter(
    "requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)

CACHE_HITS_TOTAL = Counter("cache_hits_total", "Total cache hits")
CACHE_MISS_TOTAL = Counter("cache_miss_total", "Total cache misses")
STALE_CACHE_HITS_TOTAL = Counter("stale_cache_hits_total", "Total stale cache hits")

GENERATION_DURATION_SECONDS = Histogram(
    "generation_duration_seconds",
    "Price list generation duration in seconds",
    buckets=(1, 5, 10, 30, 60, 120, 300, 600),
)

EXTERNAL_API_DURATION_SECONDS = Histogram(
    "external_api_duration_seconds",
    "External pricing API call duration in seconds",
    buckets=(1, 5, 10, 30, 60, 120, 300, 600),
)

RABBITMQ_QUEUE_SIZE = Gauge("rabbitmq_queue_size", "Current RabbitMQ queue message count")
ACTIVE_EXTERNAL_REQUESTS = Gauge("active_external_requests", "Active external API requests")
