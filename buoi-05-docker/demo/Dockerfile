# syntax=docker/dockerfile:1.7
# ---------------------------------------------------------------------------
# Dockerfile MULTI-STAGE: builder (biên dịch deps) -> runtime (slim, non-root)
# Mục tiêu: image cuối nhỏ, không chứa toolchain, chạy bằng user thường, có HEALTHCHECK.
# ---------------------------------------------------------------------------

# ============ Stage 1: builder ============
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# psycopg2-binary cần libpq ở runtime; build deps cho an toàn khi biên dịch wheel.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Cài dependencies vào 1 prefix riêng để copy sang runtime.
COPY pyproject.toml README.md ./
COPY app ./app
RUN pip install --upgrade pip && \
    pip install --prefix=/install .

# ============ Stage 2: runtime ============
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production

# Chỉ cần libpq5 (thư viện runtime của Postgres client) - không cần build tools.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 curl && rm -rf /var/lib/apt/lists/*

# Tạo user không đặc quyền.
RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

# Copy site-packages + console scripts đã cài từ builder.
COPY --from=builder /install /usr/local
COPY app ./app

USER appuser

EXPOSE 8000

# HEALTHCHECK: gọi /health, fail sau 3 lần.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
