# Price List Generator

## Содержание

- [Описание](#описание)
- [Архитектура](#архитектура)
- [Компоненты](#компоненты)
- [Быстрый старт](#быстрый-старт)
- [API](#api)
- [Стратегия кеширования](#стратегия-кеширования)
- [Stale-While-Revalidate](#stale-while-revalidate)
- [Redis Lock](#redis-lock)
- [RabbitMQ](#rabbitmq)
- [Архитектурные решения](#архитектурные-решения)
- [Примеры запросов](#примеры-запросов)
- [Разработка и тесты](#разработка-и-тесты)

---

## Описание

Сервис строит HTML-прайс-листы гостиниц на основе данных из внешнего **Pricing API**. Внешний сервис работает медленно (30 секунд — 5 минут), поэтому генерация выполняется асинхронно через **RabbitMQ**, а готовый HTML кешируется в **Redis** на 10 дней.

Основные возможности:

- Асинхронный REST API (FastAPI)
- Фоновый worker с retry и ограничением параллельных HTTP-запросов
- Stale-while-revalidate: отдача устаревшего HTML с фоновым обновлением
- Distributed lock для защиты от дублирования задач
- Структурированные JSON-логи и метрики Prometheus

---

## Архитектура

```mermaid
flowchart TB
    subgraph clients [Клиенты]
        HTTP[HTTP Client]
    end

    subgraph compose [Docker Compose]
        App[app FastAPI :8000]
        Worker[worker aio-pika]
        PricingAPI[pricing-api mock :8001]
        PG[(PostgreSQL)]
        Redis[(Redis)]
        RMQ[RabbitMQ]
    end

    HTTP --> App
    App --> Redis
    App --> PG
    App --> RMQ
    Worker --> RMQ
    Worker --> Redis
    Worker --> PG
    Worker --> PricingAPI
```

### Слои (Clean Architecture)

```
app/
  api/           # HTTP-роутеры, middleware, DI
  schemas/       # Pydantic-модели запросов/ответов
  services/      # Бизнес-логика
  repositories/  # Доступ к PostgreSQL и Redis
  models/        # SQLAlchemy ORM
  db/            # Engine, session, Redis
  clients/       # Pricing API, RabbitMQ, Redis Lock
  workers/       # RabbitMQ consumer
  templates/     # Jinja2 HTML-шаблоны
  core/          # Config, logging, metrics
  utils/         # Retry, фильтрация цен
pricing_api/     # Mock внешнего Pricing API
migrations/      # Alembic
tests/
```

Все зависимости внедряются через **FastAPI Depends()** и конструкторы сервисов.

---

## Компоненты

| Контейнер | Назначение |
|-----------|------------|
| `app` | REST API: создание задач, отдача HTML, инвалидация, метрики |
| `worker` | Потребитель RabbitMQ: fetch → save → render → cache |
| `pricing-api` | Mock внешнего API с задержками и ошибками |
| `postgres` | Хранение JSON, статусов, ошибок генерации |
| `redis` | HTML-кеш, метаданные, lock, флаги processing |
| `rabbitmq` | Очередь фоновых задач генерации |

---

## Быстрый старт

### Требования

- Docker и Docker Compose

### Запуск

```bash
# Клонировать репозиторий и перейти в каталог
cd python-prices-proxy

# Запустить весь стек одной командой
docker compose up --build
```

Сервисы после старта:

| Сервис | URL |
|--------|-----|
| API | http://localhost:8000 |
| Mock Pricing API | http://localhost:8001 |
| RabbitMQ Management | http://localhost:15672 (guest/guest) |
| Metrics | http://localhost:8000/metrics |

### Локальная разработка (без Docker)

```bash
python3 -m pip install -e ".[dev]"

# Поднять postgres, redis, rabbitmq (через compose или локально)
cp .env.example .env

# Миграции
alembic upgrade head

# API
uvicorn app.main:app --reload --port 8000

# Worker (отдельный терминал)
python -m app.workers.consumer

# Mock Pricing API (отдельный терминал)
uvicorn pricing_api.main:app --port 8001
```

---

## API

### `POST /price-lists`

Создать задачу генерации прайс-листа.

**Тело запроса:**

```json
{
  "hotel_id": "hotel-123",
  "program_id": "standard"
}
```

**Ответ `202 Accepted`:**

```json
{
  "status": "accepted",
  "task_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

Если аналогичная задача уже выполняется — новая не создаётся, возвращается существующий `task_id`.

---

### `GET /price-lists/{hotel_id}/{program_id}`

Получить HTML-прайс-лист. **Никогда не ждёт завершения генерации.**

| Сценарий | HTTP | Поведение |
|----------|------|-----------|
| HTML свежий | `200 OK` | Возвращает HTML (`text/html`) |
| HTML устарел | `200 OK` | Возвращает старый HTML + фоновое обновление |
| HTML отсутствует | `202 Accepted` | Ставит задачу в очередь (если ещё не выполняется) |

**Ответ при отсутствии кеша `202 Accepted`:**

```json
{
  "status": "processing",
  "message": "Price list is being generated. Please try again later."
}
```

Заголовки ответа при cache hit:

- `X-Cache-Hit: true/false`
- `X-Cache-Stale: true/false`
- `X-Request-ID: <uuid>`

---

### `POST /invalidate`

Инвалидация кеша.

**Варианты тела запроса:**

```json
// Конкретный прайс-лист
{"hotel_id": "hotel-123", "program_id": "standard"}

// Все программы отеля
{"hotel_id": "hotel-123"}

// Программа во всех отелях
{"program_id": "standard"}

// Полный сброс
{"all": true}
```

**Ответ `200 OK`:**

```json
{
  "status": "ok",
  "deleted_keys": 3
}
```

---

### `GET /metrics`

Метрики Prometheus:

- `requests_total{method, endpoint, status}`
- `cache_hits_total`, `cache_miss_total`, `stale_cache_hits_total`
- `generation_duration_seconds`
- `external_api_duration_seconds`
- `rabbitmq_queue_size`
- `active_external_requests`

---

### `GET /health`

Liveness probe для Docker healthcheck.

---

## Стратегия кеширования

| Параметр | Значение | Env |
|----------|----------|-----|
| TTL HTML в Redis | 10 дней | `REDIS_HTML_TTL_SECONDS=864000` |
| Порог устаревания | 200 часов | `STALE_AFTER_SECONDS=720000` |

**Ключи Redis:**

| Ключ | Назначение | TTL |
|------|------------|-----|
| `price_list:html:{hotel_id}:{program_id}` | HTML-контент | 10 дней |
| `price_list:meta:{hotel_id}:{program_id}` | `{generated_at, task_id}` | 10 дней |
| `price_list:lock:{hotel_id}:{program_id}` | Distributed lock | 10 мин |
| `price_list:processing:{hotel_id}:{program_id}` | Флаг генерации | 30 мин |

---

## Stale-While-Revalidate

Если HTML есть в Redis, но с момента `generated_at` прошло **больше 200 часов**:

1. Клиент **сразу** получает старый HTML (`200 OK`)
2. В фоне ставится задача на обновление через RabbitMQ
3. Следующий запрос после завершения worker получит свежий HTML

Если HTML отсутствует — клиент получает `202 Accepted` и должен повторить запрос позже.

```
Клиент ──GET──► API ──► Redis (HTML есть, stale?)
                         │
              ┌──────────┴──────────┐
              │ fresh               │ stale
              ▼                     ▼
           200 HTML              200 HTML + RMQ publish
              │                     │
              │ miss                │
              ▼                     ▼
           202 processing       Worker обновляет кеш
```

---

## Redis Lock

При 100 одновременных запросах на один прайс-лист генерация запускается **один раз**.

Механизм:

1. `SET price_list:lock:{hotel}:{program} <token> NX EX 600`
2. Только владелец lock публикует задачу в RabbitMQ
3. Освобождение через Lua-скрипт (compare-and-delete по token)

Lock используется в API (`POST /price-lists`, cache miss) и в worker.

---

## RabbitMQ

- Очередь: `price_list.generation` (durable)
- Сообщение: `{"task_id": "...", "hotel_id": "...", "program_id": "..."}`
- Worker: `prefetch_count=1`, manual ack после обработки

**Алгоритм worker:**

1. Получить сообщение из очереди
2. Acquire Redis lock
3. `GET /pricing/{hotel_id}/` — все цены отеля
4. Фильтрация по `program_id` (`{room_id}_{program_id}`)
5. Сохранение JSON в PostgreSQL
6. Рендер HTML (Jinja2)
7. Сохранение в Redis + обновление статуса
8. Ack сообщения

**Retry при ошибках API:** 3 попытки, backoff 1с → 2с → 4с.  
**Таймаут запроса:** 5 минут.  
**Макс. параллельных запросов к API:** 20 (`asyncio.Semaphore`).

---

## Архитектурные решения

| Решение | Обоснование |
|---------|-------------|
| Clean Architecture | Разделение HTTP, бизнес-логики и инфраструктуры |
| Repository Pattern | Тестируемость, смена хранилища без изменения сервисов |
| RabbitMQ | Долгие операции (30с–5мин) не блокируют HTTP |
| Redis cache + lock | Быстрая отдача HTML и дедупликация задач |
| Stale-while-revalidate | Низкая latency при устаревших данных |
| Pricing API по hotel_id | Один медленный запрос на отель, фильтрация по program_id |
| structlog JSON | Корреляция по `request_id`, `task_id`, `hotel_id` |
| Prometheus metrics | Наблюдаемость в production |

---

## Примеры запросов

```bash
# Создать задачу генерации
curl -s -X POST http://localhost:8000/price-lists \
  -H "Content-Type: application/json" \
  -d '{"hotel_id": "hotel-123", "program_id": "standard"}' | jq

# Получить прайс-лист (повторять при 202)
curl -s -D - http://localhost:8000/price-lists/hotel-123/standard

# Инвалидировать конкретный прайс-лист
curl -s -X POST http://localhost:8000/invalidate \
  -H "Content-Type: application/json" \
  -d '{"hotel_id": "hotel-123", "program_id": "standard"}' | jq

# Метрики
curl -s http://localhost:8000/metrics | head -20

# Mock Pricing API (медленный — для тестов задайте MOCK_MIN_DELAY_SECONDS=0)
curl -s http://localhost:8001/pricing/hotel-123/ | jq 'keys | length'
```

---

## Разработка и тесты

```bash
# Установка
python3 -m pip install -e ".[dev]"

# Тесты
python3 -m pytest tests/ -v

# Линтеры
ruff check app/ pricing_api/ tests/
black --check app/ pricing_api/ tests/
mypy app/
```

### Переменные окружения

См. [`.env.example`](.env.example). Ключевые:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/pricelist
REDIS_URL=redis://redis:6379/0
RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/
PRICING_API_URL=http://pricing-api:8001
STALE_AFTER_SECONDS=720000
REDIS_HTML_TTL_SECONDS=864000
EXTERNAL_API_MAX_CONCURRENT=20
EXTERNAL_API_TIMEOUT_SECONDS=300
```

### Mock Pricing API (ускорение для разработки)

```env
MOCK_MIN_DELAY_SECONDS=0
MOCK_MAX_DELAY_SECONDS=0
MOCK_ERROR_RATE=0
MOCK_TIMEOUT_RATE=0
```

---

## Формат данных Pricing API

`GET /pricing/{hotel_id}/` возвращает все цены отеля:

```json
{
  "101_standard": [
    {
      "date_from": "2026-07-01",
      "date_to": "2026-07-07",
      "whole": 100,
      "place": 70,
      "extra": 20,
      "child": 50
    }
  ],
  "102_all_inclusive": [...]
}
```

Ключ: `{room_id}_{program_id}`. Worker фильтрует срез по нужному `program_id` перед рендером.
