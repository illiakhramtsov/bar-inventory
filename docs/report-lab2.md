<div align="center">

МІНІСТЕРСТВО ОСВІТИ І НАУКИ УКРАЇНИ

_______________________________________________ (назва закладу вищої освіти)

Кафедра ______________________________
<br><br><br>

## ЗВІТ
### з лабораторної роботи №2
### з дисципліни «Технології DevOps»
### на тему: «Continuous Integration»

<br><br><br>
</div>

<div align="right">

Виконав(ла): студент(ка) групи __________<br>
____________________________ (ПІБ)<br><br>
Перевірив(ла): ____________________________

</div>

<div align="center">

2026

</div>

---

## 1. Мета роботи

Налаштувати безперервну інтеграцію (CI) для мікросервісного проєкту з лабораторної роботи №1: автоматичне збирання, статичний аналіз і тестування кожного сервісу на кожну зміну коду, збирання та сканування контейнерних образів, їх публікацію в реєстрі образів, а також захист основної гілки, який не дає злити зміни з помилками.

## 2. Завдання

1. Підключити CI/CD-інструмент до проєкту: конфігураційний файл пайплайну в репозиторії, автоматичний запуск на кожну зміну в Pull Request і на push у робочу гілку, відображення статусу в інтерфейсі PR.
2. Налаштувати збирання та тестування: окремий job для кожного сервісу (допускається matrix), у кожному щонайменше кроки Build і Test; jobs виконуються паралельно й незалежно; кешування залежностей.
3. Додати статичний аналіз коду (лінтер) як окремий блокуючий крок; результати мають бути видні в Pull Request.
4. Зібрати контейнерні образи сервісів в окремому job-і, що залежить від успішного завершення всіх jobs збирання й тестування; образ кожного сервісу будується з його Dockerfile без публікації. Рекомендовано — сканування образу на вразливості.
5. Опублікувати образи в реєстрі: автентифікація через секрети CI, публікація лише для push, теги — унікальний тег збірки і latest лише для основної гілки; продемонструвати docker pull і запуск.
6. Налаштувати захист основної гілки: заборона прямого push, обов'язковий Pull Request, усі перевірки пайплайну — required; продемонструвати заблокований PR.

## 3. Короткі теоретичні відомості

**Continuous Integration (CI)** — практика, за якої кожна зміна коду автоматично збирається, перевіряється лінтерами й тестами на сервері збирання. Помилки виявляються одразу після коміту, а в основну гілку потрапляє лише перевірений код.

**GitHub Actions** — вбудований у GitHub CI/CD-сервіс. Основні поняття:

* **workflow** — YAML-файл у каталозі `.github/workflows/`, що описує пайплайн і події, які його запускають (`on: push`, `on: pull_request`);
* **job** — набір кроків, що виконується на окремій віртуальній машині (runner); jobs за замовчуванням ідуть паралельно, порядок задається через `needs`;
* **step** — окрема команда (`run`) або готова дія (`uses`) всередині job-а;
* **matrix** — запуск одного job-а з різними параметрами (наприклад, для кожного сервісу); `fail-fast: false` не дає падінню однієї комбінації скасувати інші;
* **кеш** (`actions/cache`, параметр `cache` у `setup-python`/`setup-node`, `type=gha` для шарів Docker) — повторне використання завантажених залежностей між запусками;
* **секрети** — зашифровані змінні; вбудований `GITHUB_TOKEN` автоматично видається кожному запуску з правами, заданими в `permissions`.

**Статичний аналіз** перевіряє код без запуску: стиль, невикористані імпорти, потенційні помилки. **Реєстр контейнерних образів** (GitHub Container Registry, `ghcr.io`) зберігає зібрані образи з тегами. **Branch Protection Rules** — правила GitHub для гілки: обов'язковий PR, обов'язкові успішні перевірки (required status checks), заборона force-push.

## 4. Хід роботи

### 4.1. Підготовка проєкту

Роботу виконано на проєкті Bar Inventory з лабораторної роботи №1. Він складається з трьох сервісів: inventory-service (FastAPI + PostgreSQL), analytics-service (FastAPI + Redis) і frontend (nginx). Щоб кожен сервіс мав повноцінні кроки Build, Lint і Test, у проєкт внесено зміни, наведені в таблиці 4.1.

Таблиця 4.1 — Зміни в проєкті порівняно з ЛР №1

| Сервіс / файл | Зміна |
|---|---|
| inventory-service, analytics-service | Оновлено залежності до актуальних версій (FastAPI 0.166, SQLAlchemy 2.1, redis-py 8.2 тощо): `pip-audit` не знаходить відомих вразливостей. Додано Ruff, pytest-cov і httpx2 у dev-залежності; виправлено зауваження лінтера (винятки перейменовано на `*Error`, сучасний синтаксис). |
| ruff.toml (корінь) | Спільна конфігурація лінтера й форматера Ruff для обох Python-сервісів: правила pycodestyle, pyflakes, isort, bugbear, pyupgrade, pylint та ін. |
| frontend | Код розділено на ES-модулі: `js/utils.js` (чисті функції) і `js/app.js` (робота з DOM). Додано `package.json` з ESLint, 13 юніт-тестів на `node:test` та збирання через esbuild (`build.mjs` → `dist/`). |
| frontend/Dockerfile | Двостадійне збирання: стадія `build` (node:22-alpine) виконує `npm ci` і `npm run build`, стадія `runtime` (nginx) роздає зібраний `dist/`. |
| Усі Dockerfile | Оновлення пакетів базового образу (`apt-get upgrade` / `apk upgrade`) для проходження сканування; HEALTHCHECK у JSON-формі та числовий UID користувача (зауваження hadolint). |

### 4.2. Підключення CI/CD

Як CI/CD-інструмент обрано **GitHub Actions**: він вбудований у GitHub, де зберігається репозиторій, а його реєстр `ghcr.io` інтегрований з `GITHUB_TOKEN`. Пайплайн описано у файлі `.github/workflows/ci.yml` (лістинг 4.1).

*Лістинг 4.1 — Тригери, паралелізм і права пайплайну*

```
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]
  workflow_dispatch:

# Новий push у ту саму гілку/PR скасовує попередній незавершений запуск
concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

# Мінімальні права за замовчуванням; ширші права видаються лише job-у публікації
permissions:
  contents: read

env:
  PYTHON_VERSION: "3.12"
  NODE_VERSION: "22"
  IMAGE_PREFIX: bar-inventory
```

* `push` у `main` і `develop` (робочі гілки) та `pull_request` у ці гілки — пайплайн запускається на кожну зміну в PR і на кожен push;
* `workflow_dispatch` — можливість запустити пайплайн вручну;
* `concurrency` — новий коміт у ту саму гілку чи PR скасовує застарілий запуск;
* `permissions: contents: read` — мінімальні права за замовчуванням; право запису в реєстр видається лише job-у образів.

Кожен job публікує свій статус як окрему перевірку (check), тому в PR видно список усіх перевірок з позначками ✓/✗ та посиланнями на логи.

### 4.3. Збирання та тестування сервісів

Пайплайн складається з чотирьох груп jobs (рисунок 4.1).

```
   Python · inventory-service ─┐
   Python · analytics-service ─┼──► Image · inventory-service ─┐
   Frontend ───────────────────┘    Image · analytics-service ─┼──► CI passed
                                    Image · frontend ──────────┘
   (паралельно, fail-fast: false)   (needs: [python, frontend])
```

<p align="center"><i>Рисунок 4.1 — Граф залежностей jobs пайплайну</i></p>

**Python-сервіси** однотипні, тому їх об'єднано в один job з матрицею `service: [inventory-service, analytics-service]` (лістинг 4.2). `fail-fast: false` забезпечує незалежність: падіння одного сервісу не скасовує інший. Кроки: встановлення залежностей → Lint (Ruff) → **Build** (компіляція всіх модулів у байт-код `compileall` та імпорт застосунку, який перевіряє, що всі залежності встановлені й модулі коректно зв'язані) → **Test** (pytest із вимірюванням покриття та JUnit-звітом).

*Лістинг 4.2 — Job Python-сервісів (фрагмент)*

```
  python:
    name: Python · ${{ matrix.service }}
    runs-on: ubuntu-latest
    timeout-minutes: 15
    strategy:
      fail-fast: false # падіння одного сервісу не скасовує інший
      matrix:
        service: [inventory-service, analytics-service]
    defaults:
      run:
        working-directory: services/${{ matrix.service }}
    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Set up Python ${{ env.PYTHON_VERSION }} (with pip cache)
        uses: actions/setup-python@v7
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
          cache-dependency-path: |
            services/${{ matrix.service }}/requirements.txt
            services/${{ matrix.service }}/requirements-dev.txt

      - name: Install dependencies
        run: python -m pip install -r requirements-dev.txt

      - name: Lint (Ruff)
        run: |
          ruff check . --output-format=github
          ruff format --check --diff .

      - name: Build
        run: |
          python -m compileall -q app
          python -c "import app.main; print('import OK:', app.main.app.title)"

      - name: Test (pytest)
        run: >-
          python -m pytest
          --junitxml=test-results.xml
          --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml
```

Крок `Test summary` додає до сторінки запуску (Job Summary) таблицю з кількістю тестів і відсотком покриття, а `Upload test reports` зберігає JUnit- і coverage-звіти як артефакти.

**Frontend** має власний job (лістинг 4.3): `npm ci` → Lint (ESLint) → **Build** (esbuild збирає модулі в один мініфікований бандл, CSS теж мініфікується, результат зберігається артефактом `frontend-dist`) → **Test** (`node --test`).

*Лістинг 4.3 — Job фронтенду (фрагмент)*

```
  frontend:
    name: Frontend
    runs-on: ubuntu-latest
    timeout-minutes: 15
    defaults:
      run:
        working-directory: services/frontend
    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Set up Node.js ${{ env.NODE_VERSION }} (with npm cache)
        uses: actions/setup-node@v7
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
          cache-dependency-path: services/frontend/package-lock.json

      - name: Install dependencies
        run: npm ci --no-audit --no-fund

      - name: Lint (ESLint)
        # stylish-формат розпізнається problem matcher-ом setup-node → анотації у PR
        run: npx eslint . --format stylish

      - name: Build (esbuild bundle)
        run: npm run build

      - name: Test (node:test)
        run: npm test
```

**Кешування залежностей** налаштовано вбудованими механізмами дій: `setup-python` з `cache: pip` (ключ — хеш файлів `requirements*.txt` сервісу) і `setup-node` з `cache: npm` (ключ — `package-lock.json`). Для шарів Docker використовується кеш GitHub Actions (`cache-from/cache-to: type=gha`) з окремим scope для кожного сервісу. Повторний запуск без зміни залежностей бере пакети з кешу, а не з PyPI/npm.

### 4.4. Статичний аналіз коду

Для кожного стеку підключено свій інструмент (таблиця 4.2). Аналіз виконується окремим кроком **до** тестів; будь-яке порушення повертає ненульовий код виходу й завершує job з помилкою, тобто крок блокуючий.

Таблиця 4.2 — Інструменти статичного аналізу

| Сервіс | Інструмент | Що перевіряється |
|---|---|---|
| inventory-service, analytics-service | Ruff (`ruff check`, `ruff format --check`) | Помилки pyflakes, стиль PEP 8, порядок імпортів, типові баги (bugbear), застарілий синтаксис, правила pylint, форматування коду |
| frontend | ESLint 10 (`eslint.config.js`) | Рекомендовані правила `@eslint/js`, `no-unused-vars`, `eqeqeq`, `prefer-const`, `no-var`; окремі глобальні змінні для браузерного й Node-коду |
| Усі Dockerfile | hadolint | Найкращі практики Dockerfile (JSON-форма CMD/HEALTHCHECK, UID користувача, об'єднання RUN тощо); поріг — warning |

*Лістинг 4.4 — ruff.toml (фрагмент)*

```
target-version = "py312"
line-length = 120

[lint]
select = [
    "E",    # pycodestyle errors
    "W",    # pycodestyle warnings
    "F",    # pyflakes
    "I",    # isort (порядок імпортів)
    "B",    # flake8-bugbear (типові помилки)
    "UP",   # pyupgrade (сучасний синтаксис)
    "N",    # pep8-naming
    "SIM",  # flake8-simplify
    "C4",   # flake8-comprehensions
    "PL",   # pylint
    "RUF",  # ruff-specific
]
ignore = [
    "PLR2004",  # magic numbers у тестах і формулах допустимі
    "PLR0913",  # фабрика create_app приймає кілька залежностей
    "RUF001",   # кирилиця в рядках — це не помилка
    "RUF002",
    "RUF003",
]
```

Результати потрапляють у PR двома шляхами: 1) статус job-а (`Python · …`, `Frontend`, `Image · …`) у списку перевірок; 2) **анотації** прямо в рядках коду на вкладці «Files changed». Ruff запускається з `--output-format=github`, що формує команди `::error file=…,line=…::`, а `setup-node` реєструє problem matcher для stylish-виводу ESLint.

### 4.5. Збирання та сканування контейнерних образів

Job `Image · <service>` (лістинг 4.5) запускається з `needs: [python, frontend]`, тобто лише після успішного завершення всіх jobs збирання й тестування. Матриця з трьох сервісів будує образ кожного з його власного Dockerfile (з ЛР №1, з урахуванням змін з таблиці 4.1).

*Лістинг 4.5 — Job образів: збирання і сканування*

```
  image:
    name: Image · ${{ matrix.service }}
    needs: [python, frontend] # лише після успішних build+test усіх сервісів
    runs-on: ubuntu-latest
    timeout-minutes: 30
    permissions:
      contents: read
      packages: write # публікація в GitHub Container Registry
    strategy:
      fail-fast: false
      matrix:
        service: [inventory-service, analytics-service, frontend]
    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Lint Dockerfile (hadolint)
        uses: hadolint/hadolint-action@v3.1.0
        with:
          dockerfile: services/${{ matrix.service }}/Dockerfile
          failure-threshold: warning

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v4

      - name: Image metadata (tags & labels)
        id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/${{ github.repository_owner }}/${{ env.IMAGE_PREFIX }}-${{ matrix.service }}
          tags: |
            type=sha,prefix=sha-
            type=raw,value=run-${{ github.run_number }}
            type=ref,event=branch
            type=raw,value=latest,enable={{is_default_branch}}

      - name: Build image (local, no push)
        uses: docker/build-push-action@v7
        with:
          context: services/${{ matrix.service }}
          target: runtime
          load: true
          push: false
          tags: ${{ env.IMAGE_PREFIX }}/${{ matrix.service }}:ci
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha,scope=${{ matrix.service }}
          cache-to: type=gha,scope=${{ matrix.service }},mode=max

      - name: Smoke test image
        run: |
          docker image inspect "${IMAGE_PREFIX}/${SERVICE}:ci" --format 'size={{.Size}} user={{.Config.User}}'
          docker image inspect "${IMAGE_PREFIX}/${SERVICE}:ci" --format '{{json .Config.Healthcheck}}'
        env:
          SERVICE: ${{ matrix.service }}

      - name: Scan image for vulnerabilities (Grype, blocking)
        id: scan
        uses: anchore/scan-action@v7
        with:
          image: ${{ env.IMAGE_PREFIX }}/${{ matrix.service }}:ci
          fail-build: true
          severity-cutoff: high
          only-fixed: true
          output-format: table
          cache-db: true
```

* образ збирається через Buildx із `load: true, push: false` — лише локально в межах раннера, з тегом `bar-inventory/<service>:ci`;
* крок smoke-перевірки виводить розмір образу, користувача та налаштований healthcheck;
* **сканування на вразливості** — Grype (`anchore/scan-action`): job падає, якщо знайдено вразливість рівня HIGH або CRITICAL, для якої існує виправлення (`only-fixed`). Крок блокує подальшу публікацію.

### 4.6. Публікація образів у реєстрі

Обрано **GitHub Container Registry** (`ghcr.io`). Кроки публікації (лістинг 4.6) мають умову `if: github.event_name == 'push'` і для Pull Request не виконуються. Автентифікація — через вбудований секрет `GITHUB_TOKEN` з правом `packages: write`, яке видано лише цьому job-у; логіни й паролі в репозиторії не зберігаються.

*Лістинг 4.6 — Теги та публікація образів*

```
      - name: Image metadata (tags & labels)
        id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/${{ github.repository_owner }}/${{ env.IMAGE_PREFIX }}-${{ matrix.service }}
          tags: |
            type=sha,prefix=sha-
            type=raw,value=run-${{ github.run_number }}
            type=ref,event=branch
            type=raw,value=latest,enable={{is_default_branch}}
          ...
      - name: Log in to GitHub Container Registry
        if: github.event_name == 'push'
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Push image to ghcr.io
        if: github.event_name == 'push'
        uses: docker/build-push-action@v7
        with:
          context: services/${{ matrix.service }}
          target: runtime
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha,scope=${{ matrix.service }}
```

Таблиця 4.3 — Теги образів

| Тег | Коли ставиться | Приклад |
|---|---|---|
| sha-<коміт> | Кожен push — унікальний тег збірки | sha-3f2a9c1 |
| run-<номер> | Кожен push — номер запуску пайплайну | run-17 |
| <гілка> | Кожен push — остання збірка гілки | main, develop |
| latest | Лише push в основну гілку `main` (`enable={{is_default_branch}}`) | latest |

Образи публікуються як `ghcr.io/<owner>/bar-inventory-<service>`. Для перевірки працездатності опублікованих образів додано файл `docker-compose.registry.yml`, який піднімає весь стек з образів реєстру без локального збирання:

```
docker pull ghcr.io/<owner>/bar-inventory-inventory-service:latest
export GHCR_OWNER=<owner> IMAGE_TAG=latest     # або sha-<коміт>
docker compose -f docker-compose.registry.yml pull
docker compose -f docker-compose.registry.yml up -d
curl -s localhost:8000/health && curl -s localhost:8001/health
```

### 4.7. Захист основної гілки

Правила захисту гілки `main` вмикаються скриптом `scripts/setup-branch-protection.sh` через GitHub REST API (gh CLI). Те саме можна зробити вручну: Settings → Branches → Add branch protection rule. Налаштування:

* **Require a pull request before merging** — прямий push у `main` заборонений;
* **Require status checks to pass** + «Require branches to be up to date» — обов'язкові всі 7 перевірок: `Python · inventory-service`, `Python · analytics-service`, `Frontend`, `Image · inventory-service`, `Image · analytics-service`, `Image · frontend`, `CI passed`;
* **Do not allow bypassing** (`enforce_admins`) — правила діють і для власника репозиторію; force-push і видалення гілки заборонені.

Job `CI passed` має `if: always()` і перевіряє результати всіх попередніх jobs: якщо будь-який з них не `success` (зокрема `skipped` через падіння залежності), він сам падає. Так злиття блокується навіть тоді, коли залежні jobs не запускались.

*Лістинг 4.7 — Виклик API захисту гілки (фрагмент scripts/setup-branch-protection.sh)*

```
gh api --method PUT "repos/${REPO}/branches/${BRANCH}/protection" \
  -H "Accept: application/vnd.github+json" \
  --input - <<EOF
{
  "required_status_checks": {
    "strict": true,
    "checks": ${checks_json}
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
EOF

```

Для демонстрації заблокованого PR створено скрипт `scripts/demo-broken-pr.sh`. Він створює гілку з навмисною помилкою (`tests` — у формулі залишку віднімається вага повної пляшки замість порожньої; `lint` — невикористаний імпорт), пушить її і відкриває PR у `main`.

## 5. Результати виконання

### 5.1. Статичний аналіз і перевірка конфігурації

Усі перевірки пайплайну виконано локально тими самими командами, що й у CI (скрипт `scripts/ci-local.sh`). Ruff:

```
$ cd services/inventory-service && ruff check . && ruff format --check .
All checks passed!
12 files already formatted
$ cd services/analytics-service && ruff check . && ruff format --check .
All checks passed!
9 files already formatted
```

ESLint, hadolint, валідація workflow (actionlint разом із shellcheck) та аудит Python-залежностей на відомі вразливості:

```
$ npx eslint .
eslint: 0 problems

$ hadolint --failure-threshold warning services/*/Dockerfile
services/inventory-service/Dockerfile: OK
services/analytics-service/Dockerfile: OK
services/frontend/Dockerfile: OK

$ actionlint -verbose .github/workflows/ci.yml
Found total 0 errors in 59 ms for .github/workflows/ci.yml

$ pip-audit -r services/inventory-service/requirements.txt
No known vulnerabilities found
$ pip-audit -r services/analytics-service/requirements.txt
No known vulnerabilities found
```

Збирання фронтенду (крок Build):

```
$ npm run build
  dist/js/app.js       6.4kb
  dist/js/app.js.map  16.2kb
  dist/styles.css  1.8kb
dist/index.html: 2895 B
dist/styles.css: 1810 B
dist/js/app.js: 6600 B
```

### 5.2. Результати тестування

*Лістинг 5.1 — inventory-service: pytest з покриттям*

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
Name                  Stmts   Miss  Cover
app/__init__.py           0      0   100%
app/calculations.py      12      0   100%
app/config.py            10      0   100%
app/crud.py              70      0   100%
app/database.py          28      0   100%
app/main.py              64      6    91%
app/models.py            25      0   100%
app/schemas.py           38      0   100%
TOTAL                   247      6    98%
============================== 23 passed in 0.50s ==============================
```

*Лістинг 5.2 — analytics-service: pytest з покриттям*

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
Name               Stmts   Miss  Cover
app/__init__.py        0      0   100%
app/analytics.py      26      0   100%
app/clients.py        54      5    91%
app/config.py         12      0   100%
app/main.py           50      0   100%
TOTAL                142      5    96%
============================== 14 passed in 0.17s ==============================
```

*Лістинг 5.3 — frontend: node --test*

```
  ✔ екранує спецсимволи HTML (0.55805ms)
  ✔ перетворює не-рядки на рядок (0.104677ms)
✔ escapeHtml (1.427366ms)
  ✔ повертає тире для відсутнього значення (0.158987ms)
  ✔ форматує число за українською локаллю (14.31237ms)
✔ formatNumber (14.613824ms)
  ✔ true, якщо залишок менший за мінімум (0.171116ms)
  ✔ false, якщо залишок дорівнює мінімуму або більший (0.183085ms)
  ✔ false для незваженої позиції (0.157933ms)
✔ isBelowMin (0.773614ms)
  ✔ обмежує значення діапазоном 0..100 (0.101241ms)
✔ fillBarWidth (0.188896ms)
  ✔ перетворює рядки форми на числа та обрізає пробіли (0.913493ms)
  ✔ повертає помилки для некоректних даних (0.296393ms)
✔ parseItemForm (1.29935ms)
  ✔ рядковий detail (0.12776ms)
  ✔ detail-список помилок валідації FastAPI (0.062767ms)
  ✔ запасний текст, якщо тіла немає (0.039182ms)
✔ apiErrorDetail (0.298897ms)
ℹ tests 13
ℹ pass 13
ℹ fail 0
```

Таблиця 5.1 — Зведення тестів

| Сервіс | Юніт | Інтеграційні | Разом | Покриття |
|---|---|---|---|---|
| inventory-service | 9 | 14 | 23 ✓ | 98 % |
| analytics-service | 7 | 7 | 14 ✓ | 96 % |
| frontend | 13 | — | 13 ✓ | — |
| Усього | 29 | 21 | 50 ✓ |  |

### 5.3. Перевірка блокування при помилках

Режим `tests` скрипта демонстрації: формула залишку зламана, через що падають 6 тестів inventory-service. Job `Python · inventory-service` завершується з помилкою, `Image · *` не запускаються, `CI passed` падає:

```
$ pytest -q
FAILED tests/test_api.py::test_update_recalculates_weighings - assert 0.0 == ...
FAILED tests/test_api.py::test_add_weighing_updates_remaining - assert 0.0 ==...
FAILED tests/test_api.py::test_latest_weighing_is_used - assert [0.0, 0.0] ==...
FAILED tests/test_calculations.py::test_full_bottle_returns_full_volume - ass...
FAILED tests/test_calculations.py::test_half_bottle - assert 0.0 == 350.0
FAILED tests/test_calculations.py::test_weight_above_full_is_clamped - assert...
========================= 6 failed, 17 passed in 0.33s =========================
```

Режим `lint`: невикористаний імпорт в analytics-service. Ruff повертає код 1, і job падає ще до кроку тестів:

```
$ ruff check . --output-format concise
app/analytics.py:1:1: I001 [*] Import block is un-sorted or un-formatted
app/analytics.py:1:8: F401 [*] `os` imported but unused
Found 2 errors.
[*] 2 fixable with `--fix`.
exit code: 1
```

### 5.4. Робота застосунку після змін

Фронтенд, зібраний esbuild (вміст `dist/`, що потрапляє в образ nginx), перевірено в браузері з реальними inventory- та analytics-сервісами, PostgreSQL і Redis. Помилок у консолі немає. Клієнтська валідація з модуля `utils.js` спрацьовує: на скріншоті видно повідомлення про некоректну вагу пляшки (рисунок 5.1).

![Рисунок 5.1 — Веб-інтерфейс із зібраним бандлом](screenshots/frontend-lab2.png)

<p align="center"><i>Рисунок 5.1 — Веб-інтерфейс із зібраним бандлом</i></p>

### 5.5. Результати в GitHub

Скріншоти, зроблені після публікації репозиторію на GitHub і виконання пайплайну:

**Рисунок 5.2 — Вкладка Actions: граф jobs успішного запуску пайплайну для push у main**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.3 — Job Summary: таблиці тестів, покриття і результати сканування образів**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.4 — Pull Request: список перевірок з усіма статусами ✓**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.5 — Packages: опубліковані образи в ghcr.io з тегами sha-…, run-…, main, latest**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.6 — Термінал: docker pull і запуск стека з docker-compose.registry.yml, відповіді /health**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.7 — Settings → Branches: правила захисту гілки main з обов'язковими перевірками**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.8 — Заблокований PR (зламані тести/лінт): ✗ у перевірках і неактивна кнопка Merge**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

**Рисунок 5.9 — Анотація Ruff у рядку коду на вкладці Files changed**

> _[місце для скріншоту — зберегти в docs/screenshots/ і вставити сюди]_

### 5.6. Відповідність вимогам

Таблиця 5.2 — Виконання пунктів завдання

| Вимога | Реалізація |
|---|---|
| 1. Конфігурація пайплайну в репозиторії | `.github/workflows/ci.yml` (GitHub Actions) |
| 1. Запуск на PR і push у робочу гілку | `on: pull_request` / `on: push` для `main`, `develop` |
| 1. Статус у PR | Кожен job — окрема перевірка в PR; `CI passed` — агрегований статус |
| 2. Окремий job на сервіс (matrix) | `Python · <service>` (matrix ×2), `Frontend` |
| 2. Кроки Build і Test | Python: `compileall` + імпорт / `pytest`; Frontend: esbuild / `node --test` |
| 2. Паралельність і незалежність | Jobs без `needs`, `fail-fast: false` |
| 2. Кешування залежностей | `setup-python cache: pip`, `setup-node cache: npm`, `type=gha` для Docker |
| 3. Лінтер для кожного стеку | Ruff (Python), ESLint (JS), hadolint (Dockerfile) |
| 3. Блокуючий крок до тестів | Крок `Lint` перед `Build`/`Test`; ненульовий код виходу → job падає |
| 3. Результати в PR | Статус перевірки + анотації (`--output-format=github`, problem matcher) |
| 4. Окремий job образів з needs | `Image · <service>`, `needs: [python, frontend]` |
| 4. Образ кожного сервісу з Dockerfile | Matrix ×3, `context: services/<service>` |
| 4. Лише локальне збирання | `load: true, push: false` |
| 4. Сканування (рекомендовано) | Grype, HIGH+, `only-fixed`, блокує публікацію |
| 5. Реєстр і автентифікація секретом | ghcr.io, `GITHUB_TOKEN`, `packages: write` лише для job-а образів |
| 5. Публікація лише для push | `if: github.event_name == 'push'` |
| 5. Унікальний тег + latest для main | `sha-…`, `run-…`; `latest` з `enable={{is_default_branch}}` |
| 5. docker pull + запуск | `docker-compose.registry.yml`, рисунки 5.5–5.6 |
| 6. Branch protection, обов'язковий PR | `scripts/setup-branch-protection.sh`, рисунок 5.7 |
| 6. Required status checks | Усі 7 перевірок, `strict: true`, `enforce_admins: true` |
| 6. Демонстрація заблокованого PR | `scripts/demo-broken-pr.sh tests\|lint`, п. 5.3, рисунок 5.8 |

## 6. Висновки

У ході лабораторної роботи для проєкту Bar Inventory налаштовано безперервну інтеграцію на GitHub Actions. Пайплайн запускається на кожен push у робочі гілки й на кожен Pull Request. Для кожного сервісу виконуються паралельні й незалежні jobs: Python-сервіси об'єднано матрицею, фронтенд має окремий job. Кожен job проходить кроки статичного аналізу (Ruff, ESLint), збирання (компіляція й перевірка імпорту, бандлинг esbuild) і тестування (50 автоматичних тестів, покриття бекенду 96–98 %). Залежності pip, npm і шари Docker кешуються.

Після успішного проходження всіх перевірок окремий job будує Docker-образ кожного сервісу, перевіряє Dockerfile лінтером hadolint, а образ — сканером вразливостей Grype. Для push-подій образи публікуються в GitHub Container Registry з унікальними тегами (`sha-…`, `run-…`) і тегом `latest` для основної гілки. Автентифікація виконується через `GITHUB_TOKEN` без збереження облікових даних у репозиторії.

Основну гілку захищено: зміни приймаються лише через Pull Request, а всі перевірки пайплайну обов'язкові. Демонстрація з навмисно зламаними тестами й лінтом підтвердила, що пайплайн падає і злиття такого PR заблоковане. Отримано практичні навички побудови CI-пайплайнів, роботи з матрицями й залежностями jobs, кешуванням, статичним аналізом, контейнерними реєстрами та правилами захисту гілок.
