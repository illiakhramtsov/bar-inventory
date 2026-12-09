# syntax=docker/dockerfile:1

# ---------- base: спільна основа для всіх стадій ----------
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# Оновлюємо системні пакети базового образу, щоб закрити відомі вразливості (перевіряє сканер у CI)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# ---------- test: образ для запуску тестів (docker build --target test .) ----------
FROM base AS test
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt
COPY . .
RUN python -m pytest

# ---------- runtime: мінімальний робочий образ ----------
FROM base AS runtime
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8001/health', timeout=2).status == 200 else 1)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
