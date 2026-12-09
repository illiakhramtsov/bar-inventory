# Bar Inventory — облік залишків бару за вагою пляшок

Навчальний мікросервісний веб-застосунок для лабораторних робіт з дисципліни **«Технології DevOps»**.
Бармен зважує пляшки, система переводить вагу в залишок напою (мл), а окремий сервіс аналітики
показує, яких позицій бракує і скільки пляшок замовити.

## Архітектура

```mermaid
flowchart LR
    U[Браузер] -->|:8080| F[frontend<br/>nginx: статика + reverse proxy]
    F -->|/api/items| I[inventory-service<br/>FastAPI :8000]
    F -->|/api/analytics| A[analytics-service<br/>FastAPI :8001]
    A -->|HTTP GET /api/items| I
    I -->|SQLAlchemy| DB[(PostgreSQL 16)]
    A -->|кеш| R[(Redis 7)]
```

| Сервіс | Технології | Порт | Призначення |
|---|---|---|---|
| `frontend` | nginx 1.27, HTML/CSS/JS | 8080 → 80 | Веб-інтерфейс, проксі запитів до API |
| `inventory` | Python 3.12, FastAPI, SQLAlchemy 2, psycopg 3 | 8000 | CRUD позицій, зважування, розрахунок залишку |
| `analytics` | Python 3.12, FastAPI, httpx, redis-py | 8001 | Звіт про дефіцит, зведення, кеш у Redis |
| `db` | PostgreSQL 16 (alpine) | 5432 | Зберігання позицій і зважувань |
| `redis` | Redis 7 (alpine) | — (лише внутрішня мережа) | Кеш результатів аналітики |

## Структура репозиторію

```
bar-inventory/
├── docker-compose.yml          # підіймає весь проєкт (5 контейнерів)
├── .env.example                # змінні оточення (порти, креденшели БД, TTL кешу)
├── services/
│   ├── inventory-service/      # мікросервіс №1 + PostgreSQL
│   │   ├── app/                # main.py, models.py, schemas.py, crud.py, calculations.py ...
│   │   ├── tests/              # юніт- та інтеграційні тести (pytest)
│   │   ├── Dockerfile          # multi-stage: base → test → runtime
│   │   └── requirements*.txt
│   ├── analytics-service/      # мікросервіс №2 + Redis
│   │   ├── app/                # main.py, analytics.py, clients.py, config.py
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   └── requirements*.txt
│   └── frontend/               # nginx + статичний SPA
│       ├── public/             # index.html, app.js, styles.css
│       ├── nginx.conf
│       └── Dockerfile
└── docs/
    ├── report.md               # звіт до лабораторної роботи №1
    └── screenshots/
```

## Швидкий старт (Docker)

Потрібні: Docker Engine 24+ і Docker Compose v2.

```bash
git clone <URL-вашого-репозиторію> bar-inventory
cd bar-inventory
cp .env.example .env            # необов'язково: без .env використовуються значення за замовчуванням
docker compose up -d --build
docker compose ps               # усі сервіси мають бути у стані "healthy"
```

Після запуску:

| URL | Що там |
|---|---|
| http://localhost:8080 | Веб-інтерфейс |
| http://localhost:8000/docs | Swagger UI inventory-service |
| http://localhost:8001/docs | Swagger UI analytics-service |
| http://localhost:8000/health, http://localhost:8001/health | Перевірки стану |

За замовчуванням (`SEED_DEMO_DATA=true`) inventory-service під час першого старту заповнює БД п'ятьма демо-позиціями.

Зупинка:

```bash
docker compose down        # зупинити й видалити контейнери (дані БД зберігаються у volume pg_data)
docker compose down -v     # те саме + видалити volume з даними
```

## Тести

**У Docker** (стадія `test` у Dockerfile; збірка падає, якщо хоч один тест не пройшов):

```bash
docker build --target test -t inventory-tests services/inventory-service
docker build --target test -t analytics-tests services/analytics-service
```

**Локально** (Python 3.12+):

```bash
cd services/inventory-service
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest

cd ../analytics-service
pip install -r requirements-dev.txt
pytest
```

| Сервіс | Юніт-тести | Інтеграційні тести | Разом |
|---|---|---|---|
| inventory-service | 9 (`test_calculations.py`) | 14 (`test_api.py`: FastAPI + SQLAlchemy + SQLite in-memory) | 23 |
| analytics-service | 7 (`test_analytics.py`) | 7 (`test_api.py`: FastAPI + fakeredis + mock inventory через `httpx.MockTransport`) | 14 |

## Запуск без Docker (для розробки)

```bash
# PostgreSQL і Redis мають бути запущені локально
cd services/inventory-service
DATABASE_URL=postgresql+psycopg://bar:bar@localhost:5432/bar_inventory SEED_DEMO_DATA=true \
  uvicorn app.main:app --port 8000

cd services/analytics-service
INVENTORY_URL=http://localhost:8000 REDIS_URL=redis://localhost:6379/0 \
  uvicorn app.main:app --port 8001
```

## REST API

### inventory-service (`:8000`)

| Метод | Шлях | Опис |
|---|---|---|
| GET | `/health` | Стан сервісу та з'єднання з БД (503, якщо БД недоступна) |
| GET | `/api/items` | Список позицій з поточним залишком |
| POST | `/api/items` | Створити позицію (409 — дублікат назви, 422 — некоректні дані) |
| GET | `/api/items/{id}` | Одна позиція (404, якщо немає) |
| PUT | `/api/items/{id}` | Оновити позицію (залишки в історії перераховуються) |
| DELETE | `/api/items/{id}` | Видалити позицію разом з історією зважувань |
| POST | `/api/items/{id}/weighings` | Додати зважування `{"weight_g": 850}` |
| GET | `/api/items/{id}/weighings` | Історія зважувань |

Формула залишку: `remaining_ml = (weight − empty) / (full − empty) × volume`, з обмеженням до `[0, volume]`.

### analytics-service (`:8001`)

| Метод | Шлях | Опис |
|---|---|---|
| GET | `/health` | Стан Redis та inventory-service (503 — `degraded`) |
| GET | `/api/analytics/shortages` | Позиції нижче мінімального запасу, дефіцит, к-сть пляшок до замовлення |
| GET | `/api/analytics/summary` | Зведення: кількість позицій, загальний залишок, середня заповненість, розподіл за категоріями |
| POST | `/api/analytics/cache/clear` | Очистити кеш аналітики |

Відповіді аналітики мають поле `cached`: `false` означає свіжий розрахунок, `true` — результат з Redis (TTL задає `CACHE_TTL_SECONDS`).
Якщо Redis недоступний, сервіс продовжує працювати без кешу.

## Змінні оточення

| Змінна | За замовчуванням | Опис |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `bar_inventory` / `bar` / `bar` | Параметри PostgreSQL |
| `POSTGRES_PORT` | `5432` | Порт БД на хості |
| `INVENTORY_PORT` | `8000` | Порт inventory-service на хості |
| `SEED_DEMO_DATA` | `true` | Заповнити порожню БД демо-даними |
| `ANALYTICS_PORT` | `8001` | Порт analytics-service на хості |
| `CACHE_TTL_SECONDS` | `30` | Час життя кешу аналітики |
| `FRONTEND_PORT` | `8080` | Порт веб-інтерфейсу на хості |

## Публікація на GitHub

```bash
git init -b main          # якщо репозиторій ще не ініціалізований
git add .
git commit -m "Lab 1: Dockerfiles and docker-compose for bar-inventory"
git remote add origin https://github.com/<username>/bar-inventory.git
git push -u origin main
```
