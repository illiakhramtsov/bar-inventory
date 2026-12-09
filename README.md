# Bar Inventory — облік залишків бару за вагою пляшок

[![CI](https://github.com/illiakhramtsov/bar-inventory/actions/workflows/ci.yml/badge.svg)](https://github.com/illiakhramtsov/bar-inventory/actions/workflows/ci.yml)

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
├── .github/
│   ├── workflows/ci.yml        # CI-пайплайн GitHub Actions (лаб. №2)
│   └── pull_request_template.md
├── docker-compose.yml          # підіймає весь проєкт (5 контейнерів, локальне збирання)
├── docker-compose.registry.yml # той самий стек з образів ghcr.io
├── .env.example                # змінні оточення (порти, креденшели БД, TTL кешу)
├── ruff.toml                   # конфігурація лінтера Ruff для Python-сервісів
├── scripts/
│   ├── ci-local.sh             # локальний прогін усіх перевірок CI
│   ├── setup-branch-protection.sh  # Branch Protection Rules для main через gh CLI
│   └── demo-broken-pr.sh       # демонстрація заблокованого PR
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
│       ├── public/             # index.html, styles.css, js/app.js, js/utils.js
│       ├── tests/              # юніт-тести (node:test)
│       ├── build.mjs           # збирання (esbuild: bundling + мініфікація → dist/)
│       ├── eslint.config.js
│       ├── package.json / package-lock.json
│       ├── nginx.conf
│       └── Dockerfile          # multi-stage: node (build) → nginx (runtime)
└── docs/
    ├── report.md / report.docx       # звіт до лабораторної роботи №1
    ├── report-lab2.md / report-lab2.docx  # звіт до лабораторної роботи №2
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

**Локально — усі перевірки CI одним скриптом** (Python 3.12+, Node.js 22+):

```bash
./scripts/ci-local.sh
```

**Локально — окремо по сервісах:**

```bash
cd services/inventory-service            # або analytics-service
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
ruff check . && ruff format --check .    # лінт
pytest --cov=app                         # тести + покриття

cd services/frontend
npm ci
npm run lint && npm run build && npm test
```

| Сервіс | Юніт-тести | Інтеграційні тести | Разом |
|---|---|---|---|
| inventory-service | 9 (`test_calculations.py`) | 14 (`test_api.py`: FastAPI + SQLAlchemy + SQLite in-memory) | 23 |
| analytics-service | 7 (`test_analytics.py`) | 7 (`test_api.py`: FastAPI + fakeredis + mock inventory через `httpx.MockTransport`) | 14 |
| frontend | 13 (`tests/utils.test.js`, `node:test`) | — | 13 |

## CI/CD (GitHub Actions)

Пайплайн `.github/workflows/ci.yml` запускається на кожен **push** у `main`/`develop` і на кожен **Pull Request** у ці гілки.
Статус кожного job-а видно прямо в PR.

```mermaid
flowchart LR
    subgraph parallel["паралельно, fail-fast: false"]
      P1["Python · inventory-service<br/>Ruff → build → pytest"]
      P2["Python · analytics-service<br/>Ruff → build → pytest"]
      F["Frontend<br/>ESLint → esbuild → node:test"]
    end
    P1 & P2 & F --> I["Image · service ×3<br/>hadolint → docker build → Grype scan<br/>→ push у ghcr.io (лише push)"]
    I --> G["CI passed"]
```

| Job | Кроки | Кеш |
|---|---|---|
| `Python · <service>` (matrix ×2) | Install → **Lint** (`ruff check`, `ruff format --check`) → **Build** (`compileall`, імпорт застосунку) → **Test** (`pytest` + coverage, JUnit-звіт) | pip (`setup-python`, ключ — `requirements*.txt`) |
| `Frontend` | `npm ci` → **Lint** (ESLint) → **Build** (esbuild → `dist/`, артефакт) → **Test** (`node --test`) | npm (`setup-node`, ключ — `package-lock.json`) |
| `Image · <service>` (matrix ×3, `needs: [python, frontend]`) | hadolint → `docker build` (`load`, без push) → smoke-перевірка → **Grype** (блокує при HIGH/CRITICAL з доступним виправленням) → login + **push** у `ghcr.io` (лише для `push`) | шари Docker (`type=gha`) |
| `CI passed` | Агрегований статус усіх jobs | — |

**Теги образів** (`ghcr.io/<owner>/bar-inventory-<service>`):

| Тег | Коли | Приклад |
|---|---|---|
| `sha-<коміт>` | кожен push (унікальний) | `sha-3f2a9c1` |
| `run-<номер запуску>` | кожен push (унікальний) | `run-17` |
| `<гілка>` | кожен push | `main`, `develop` |
| `latest` | лише push у `main` | `latest` |

Автентифікація в реєстрі — через вбудований секрет `GITHUB_TOKEN` (права `packages: write` видаються лише job-у образів), облікові дані в репозиторії не зберігаються.

**Запуск опублікованих образів:**

```bash
docker pull ghcr.io/<owner>/bar-inventory-inventory-service:latest
export GHCR_OWNER=<owner> IMAGE_TAG=latest
docker compose -f docker-compose.registry.yml up -d
```

**Захист гілки `main`** (потрібен gh CLI з правами admin; запускати після першого прогону CI):

```bash
./scripts/setup-branch-protection.sh            # PR обов'язковий, усі 7 перевірок — required
./scripts/demo-broken-pr.sh tests               # PR зі зламаними тестами → злиття заблоковане
./scripts/demo-broken-pr.sh lint                # PR з порушенням лінтера → злиття заблоковане
```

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
git remote add origin https://github.com/illiakhramtsov/bar-inventory.git
git push -u origin main
```
