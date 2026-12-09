<div align="center">

МІНІСТЕРСТВО ОСВІТИ І НАУКИ УКРАЇНИ

Кафедра програмної інженерії

<br><br><br>

## ЗВІТ
### з лабораторної роботи №1
### з дисципліни «Технології DevOps»
### на тему: «Віртуалізація та контейнеризація»

<br><br><br>

</div>

<div align="right">

Виконав(ла): студент(ка) групи __________<br>
____________________________ (ПІБ)<br>
Спеціальність: 121 «Інженерія програмного забезпечення»<br><br>
Перевірив(ла): ____________________________

</div>

<div align="center">

<br><br>
2026

</div>

---

## 1. Мета роботи

Опанувати контейнеризацію веб-застосунку за допомогою Docker: написати Dockerfile для кожної
частини мікросервісного проєкту, описати всю інфраструктуру (застосунки, база даних, кеш) в одному
файлі `docker-compose.yml`, запустити проєкт однією командою та розмістити його у віддаленому
репозиторії системи контролю версій.

## 2. Завдання

1. Вибрати проєкт, який використовуватиметься в цій і наступних лабораторних. Він має бути
   веб-застосунком, що взаємодіє з базою даних або іншими інфраструктурними елементами, містити
   юніт- або інтеграційні тести і, бажано, складатися з кількох частин (мікросервісів).
2. Створити Dockerfile для проєкту (для кожного мікросервісу окремо).
3. Створити `docker-compose.yml`, який повністю підіймає проєкт з усіма частинами, включно з БД.
4. Залити проєкт на GitHub або в іншу віддалену систему контролю версій.

## 3. Короткі теоретичні відомості

**Віртуалізація** дає змогу запускати на одному фізичному сервері кілька ізольованих віртуальних машин,
кожна з яких має власне ядро ОС. **Контейнеризація** — легша форма ізоляції: контейнери спільно
використовують ядро хоста, а ізоляцію процесів, файлової системи та мережі забезпечують механізми ядра
Linux (namespaces, cgroups). Тому контейнери стартують за секунди та займають мегабайти, а не гігабайти.

* **Dockerfile** — текстовий опис послідовності кроків збирання образу (`FROM`, `COPY`, `RUN`, `CMD` тощо).
  Кожна інструкція створює шар образу, шари кешуються.
* **Multi-stage build** — кілька стадій `FROM ... AS name` в одному Dockerfile. Дає змогу, наприклад,
  мати окрему стадію для тестів і мінімальний фінальний образ без dev-залежностей.
* **Docker Compose** — інструмент для опису й запуску багатоконтейнерних застосунків у файлі YAML:
  сервіси, мережі, томи, змінні оточення, залежності між сервісами (`depends_on`) і перевірки стану
  (`healthcheck`).

## 4. Хід роботи

### 4.1. Вибір та розробка проєкту

Для лабораторних розроблено проєкт **Bar Inventory** — систему обліку залишків алкоголю в барі за
вагою пляшок (тема перегукується з дипломною роботою). Проєкт відповідає всім вимогам пункту 1:

| Вимога | Як виконано |
|---|---|
| a. Будь-яка мова / технології | Python 3.12, FastAPI, SQLAlchemy 2, nginx, PostgreSQL, Redis |
| b. Веб-застосунок, що працює з БД та інфраструктурою | REST API + веб-інтерфейс; дані у PostgreSQL, кеш аналітики у Redis |
| c. Юніт- та інтеграційні тести | 37 тестів pytest: 16 юніт-тестів і 21 інтеграційний |
| d. Кілька частин (мікросервіси) | 3 власні сервіси (`inventory`, `analytics`, `frontend`) + 2 інфраструктурні (`db`, `redis`) |

**Архітектура:**

```
                  ┌──────────────────────────┐
  Браузер ──:8080─►  frontend (nginx)        │
                  │  статика + reverse proxy │
                  └─────┬──────────────┬─────┘
             /api/items │              │ /api/analytics
                        ▼              ▼
          ┌─────────────────┐   ┌──────────────────┐
          │ inventory :8000 │◄──┤ analytics :8001  │
          │ FastAPI         │   │ FastAPI          │
          └───────┬─────────┘   └────────┬─────────┘
                  ▼                      ▼
           PostgreSQL 16              Redis 7
```

* **inventory-service** зберігає позиції бару (об'єм пляшки, вага повної та порожньої, мінімальний запас)
  та зважування. Залишок рахується за формулою
  `remaining_ml = (weight − empty) / (full − empty) × volume`.
* **analytics-service** отримує позиції з inventory-service по HTTP, формує звіт про дефіцит
  (скільки мл бракує і скільки пляшок замовити) та зведену статистику. Результати кешуються в Redis.
* **frontend** — nginx, що віддає односторінковий інтерфейс і проксіює `/api/...` до бекендів,
  тому браузер працює з одним origin і CORS не потрібен.

Фрагмент бізнес-логіки (`services/inventory-service/app/calculations.py`):

```python
def remaining_volume_ml(weight_g, full_weight_g, empty_weight_g, volume_ml) -> float:
    if full_weight_g <= empty_weight_g:
        raise ValueError("full_weight_g must be greater than empty_weight_g")
    if volume_ml <= 0:
        raise ValueError("volume_ml must be positive")
    liquid_share = (weight_g - empty_weight_g) / (full_weight_g - empty_weight_g)
    liquid_share = max(0.0, min(1.0, liquid_share))
    return round(liquid_share * volume_ml, 1)
```

Фрагмент кешування в analytics-service (`services/analytics-service/app/main.py`):

```python
def cached(key: str, compute) -> dict:
    hit = cache.get(key)
    if hit is not None:
        return {"cached": True, "data": hit}
    data = compute(inventory.fetch_items())
    cache.set(key, data)
    return {"cached": False, "data": data}
```

### 4.2. Dockerfile для кожного сервісу

Для Python-сервісів використано **multi-stage** Dockerfile з трьома стадіями:

* `base` — спільна основа (`python:3.12-slim`, змінні оточення Python/pip);
* `test` — встановлює dev-залежності та запускає `pytest` (`docker build --target test ...`);
  збірка падає, якщо хоч один тест не пройшов. Стадія знадобиться в наступній лабораторній (CI);
* `runtime` — фінальний образ лише з робочими залежностями, запускається від непривілейованого
  користувача `appuser`, має `HEALTHCHECK`.

`services/inventory-service/Dockerfile`:

```dockerfile
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

FROM base AS test
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt
COPY . .
RUN python -m pytest

FROM base AS runtime
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Dockerfile analytics-service має таку саму структуру (порт 8001). Спочатку копіюється лише
`requirements.txt`, а потім код: так шар із залежностями кешується і не перезбирається при кожній
зміні коду.

`services/frontend/Dockerfile`:

```dockerfile
FROM nginx:1.27-alpine
RUN rm /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/bar-inventory.conf
COPY public/ /usr/share/nginx/html/
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD wget -qO- http://127.0.0.1/healthz || exit 1
```

Для кожного сервісу є `.dockerignore`, який не пускає в контекст збірки кеш Python, віртуальні
оточення та `.env`.

### 4.3. docker-compose.yml

Файл `docker-compose.yml` описує 5 сервісів, 2 мережі та 1 том:

| Сервіс | Образ / збірка | Залежить від | Healthcheck |
|---|---|---|---|
| `db` | `postgres:16-alpine` | — | `pg_isready` |
| `redis` | `redis:7-alpine` | — | `redis-cli ping` |
| `inventory` | `./services/inventory-service` (target `runtime`) | `db` (healthy) | `GET /health` |
| `analytics` | `./services/analytics-service` (target `runtime`) | `redis`, `inventory` (healthy) | `GET /health` |
| `frontend` | `./services/frontend` | `inventory`, `analytics` (healthy) | `GET /healthz` |

Ключові рішення:

* `depends_on` з `condition: service_healthy` гарантує правильний порядок старту: БД → inventory →
  analytics → frontend. Без цього сервіс міг би стартувати раніше, ніж PostgreSQL готовий приймати з'єднання.
* Дві мережі: `backend` (БД, Redis, API) і `frontend` (nginx та API). Контейнер nginx не має прямого
  доступу до PostgreSQL і Redis.
* Іменований том `pg_data` зберігає дані БД між перезапусками контейнерів.
* Усі порти й креденшели параметризовані через змінні з `.env` зі значеннями за замовчуванням
  (`${POSTGRES_USER:-bar}`), тому проєкт стартує навіть без `.env`.

Фрагмент `docker-compose.yml`:

```yaml
  inventory:
    build:
      context: ./services/inventory-service
      target: runtime
    image: bar-inventory/inventory-service:latest
    restart: unless-stopped
    environment:
      DATABASE_URL: postgresql+psycopg://${POSTGRES_USER:-bar}:${POSTGRES_PASSWORD:-bar}@db:5432/${POSTGRES_DB:-bar_inventory}
      SEED_DEMO_DATA: ${SEED_DEMO_DATA:-true}
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "${INVENTORY_PORT:-8000}:8000"
    networks:
      - backend
      - frontend
```

Запуск усього проєкту:

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
```

### 4.4. Розміщення у віддаленому репозиторії

```bash
git init -b main
git add .
git commit -m "Lab 1: Dockerfiles and docker-compose for bar-inventory"
git remote add origin https://github.com/<username>/bar-inventory.git
git push -u origin main
```

Посилання на репозиторій: `https://github.com/<username>/bar-inventory`

## 5. Результати

### 5.1. Тести

inventory-service — 23 тести (9 юніт + 14 інтеграційних):

```
tests/test_api.py::test_health PASSED
tests/test_api.py::test_list_items_empty PASSED
tests/test_api.py::test_create_and_get_item PASSED
tests/test_api.py::test_create_duplicate_name_returns_409 PASSED
tests/test_api.py::test_create_invalid_weights_returns_422 PASSED
tests/test_api.py::test_get_missing_item_returns_404 PASSED
tests/test_api.py::test_update_item PASSED
tests/test_api.py::test_update_recalculates_weighings PASSED
tests/test_api.py::test_delete_item PASSED
tests/test_api.py::test_add_weighing_updates_remaining PASSED
tests/test_api.py::test_latest_weighing_is_used PASSED
tests/test_api.py::test_weighing_for_missing_item_returns_404 PASSED
tests/test_api.py::test_weighing_negative_weight_returns_422 PASSED
tests/test_api.py::test_seed_demo_data_is_idempotent PASSED
tests/test_calculations.py::test_full_bottle_returns_full_volume PASSED
tests/test_calculations.py::test_empty_bottle_returns_zero PASSED
tests/test_calculations.py::test_half_bottle PASSED
tests/test_calculations.py::test_weight_above_full_is_clamped PASSED
tests/test_calculations.py::test_weight_below_empty_is_clamped PASSED
tests/test_calculations.py::test_invalid_weights_raise PASSED
tests/test_calculations.py::test_invalid_volume_raises PASSED
tests/test_calculations.py::test_fill_percent PASSED
tests/test_calculations.py::test_fill_percent_invalid_volume PASSED
============================== 23 passed in 0.26s ==============================
```

analytics-service — 14 тестів (7 юніт + 7 інтеграційних):

```
tests/test_analytics.py::test_shortage_report_contains_only_items_below_min PASSED
tests/test_analytics.py::test_shortage_report_sorted_by_deficit_and_bottles_calculated PASSED
tests/test_analytics.py::test_bottles_to_order_rounds_up PASSED
tests/test_analytics.py::test_item_exactly_at_min_is_not_shortage PASSED
tests/test_analytics.py::test_shortage_report_empty_input PASSED
tests/test_analytics.py::test_summary PASSED
tests/test_analytics.py::test_summary_empty PASSED
tests/test_api.py::test_health_ok PASSED
tests/test_api.py::test_health_degraded_when_inventory_down PASSED
tests/test_api.py::test_shortages_first_call_not_cached_then_cached PASSED
tests/test_api.py::test_summary_endpoint PASSED
tests/test_api.py::test_cache_clear_forces_refetch PASSED
tests/test_api.py::test_inventory_error_returns_502 PASSED
tests/test_api.py::test_works_without_redis PASSED
============================== 14 passed in 0.08s ==============================
```

### 5.2. Перевірка роботи системи

Перевірки стану всіх сервісів:

```
$ curl -s localhost:8000/health
{"status":"ok","service":"inventory-service","database":"up"}
$ curl -s localhost:8001/health
{"status":"ok","service":"analytics-service","redis":"up","inventory":"up"}
$ curl -s localhost:8080/healthz
ok
```

Звіт про дефіцит через nginx. Перший запит рахується наново, повторний береться з Redis:

```
$ curl -s localhost:8080/api/analytics/shortages
{"cached":false,"data":[{"id":3,"name":"Finlandia 0.5","category":"vodka","remaining_ml":74.5,
 "min_stock_ml":250.0,"deficit_ml":175.5,"bottles_to_order":1},{"id":5,"name":"Beefeater 0.7",
 "category":"gin","remaining_ml":142.2,"min_stock_ml":300.0,"deficit_ml":157.8,"bottles_to_order":1},
 {"id":1,"name":"Jameson 0.7","category":"whiskey","remaining_ml":254.5,"min_stock_ml":300.0,
 "deficit_ml":45.5,"bottles_to_order":1}]}
$ curl -s localhost:8080/api/analytics/shortages
{"cached":true,"data":[...той самий результат...]}
```

Зведення:

```
$ curl -s localhost:8080/api/analytics/summary
{"cached":false,"data":{"total_items":5,"counted_items":5,"not_counted_items":0,"items_below_min":3,
 "total_remaining_ml":1850.5,"average_fill_percent":41.9,"remaining_ml_by_category":{"gin":142.2,
 "rum":884.2,"vermouth":495.1,"vodka":74.5,"whiskey":254.5}}}
```

Створення позиції та зважування (Aperol: 810 г при повній 1650 г і порожній 600 г → 200 мл):

```
$ curl -s -X POST localhost:8080/api/items -H 'Content-Type: application/json' \
   -d '{"name":"Aperol 1.0","category":"aperitif","volume_ml":1000,"full_weight_g":1650,"empty_weight_g":600,"min_stock_ml":500}'
{"name":"Aperol 1.0","category":"aperitif","volume_ml":1000.0,...,"id":6,"remaining_ml":null,...}
$ curl -s -X POST localhost:8080/api/items/6/weighings -H 'Content-Type: application/json' -d '{"weight_g":810}'
{"id":6,"item_id":6,"weight_g":810.0,"remaining_ml":200.0,"counted_at":"2026-12-09T20:14:17.608255+02:00"}
```

Обробка помилок: `GET /api/items/999` → `404`, повторне створення позиції з тією ж назвою → `409`.

Дані в PostgreSQL:

```
$ psql -U bar -d bar_inventory -c "select i.id, i.name, count(w.id) weighings from items i left join weighings w on w.item_id=i.id group by i.id order by i.id;"
 id |           name           | weighings
----+--------------------------+-----------
  1 | Jameson 0.7              |         1
  2 | Bacardi Carta Blanca 1.0 |         1
  3 | Finlandia 0.5            |         1
  4 | Martini Bianco 1.0       |         1
  5 | Beefeater 0.7            |         1
  6 | Aperol 1.0               |         1
(6 rows)
```

Веб-інтерфейс (http://localhost:8080):

![Веб-інтерфейс Bar Inventory](screenshots/frontend.png)

### 5.3. Запуск у Docker

Перевірка синтаксису compose-файлу:

```
$ docker compose config --services
db
inventory
redis
analytics
frontend
```

Скріншоти, які треба додати після запуску на своєму комп'ютері (зберегти в `docs/screenshots/`):

1. `docker compose up -d --build` — успішна збірка образів (`docker-compose-up.png`);
2. `docker compose ps` — усі 5 контейнерів у стані `running (healthy)` (`docker-compose-ps.png`);
3. `docker images | grep bar-inventory` — три зібрані образи (`docker-images.png`);
4. `docker build --target test services/inventory-service` — тести всередині контейнера (`docker-test.png`);
5. сторінка репозиторію на GitHub (`github.png`).

## 6. Висновки

У ході лабораторної роботи розроблено мікросервісний веб-застосунок Bar Inventory: два бекенд-сервіси
на FastAPI, фронтенд на nginx, база даних PostgreSQL і кеш Redis. Для кожного власного сервісу створено
Dockerfile. Python-сервіси збираються в кілька стадій: окрема стадія запускає тести, а фінальний
образ мінімальний, працює від непривілейованого користувача й має healthcheck. Файл
`docker-compose.yml` піднімає всі п'ять контейнерів однією командою. Порядок старту гарантують
перевірки стану, мережі розділено на backend і frontend, дані БД зберігаються в іменованому томі,
а конфігурацію винесено у змінні оточення.

Написано 37 автоматичних тестів (16 юніт і 21 інтеграційний). Вони виконуються як локально, так і на
стадії збирання Docker-образу, тож проєкт готовий до налаштування CI/CD у наступній лабораторній
роботі. Отримано практичні навички контейнеризації застосунків, роботи з Docker Compose,
налаштування міжсервісної взаємодії в контейнерній мережі та публікації проєкту у віддаленому
репозиторії.
