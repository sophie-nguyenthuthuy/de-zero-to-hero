# syntax=docker/dockerfile:1
# Multi-stage build cho ETL PhởViệt. Dùng uv để cài deps nhanh & reproducible.

# ---- Stage 1: builder ----
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# Cài deps trước (tận dụng layer cache), chưa cần source.
COPY pyproject.toml README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv venv /opt/venv && uv pip install --python /opt/venv \
        pandas pyarrow "pydantic>=2.7" pydantic-settings loguru rich tqdm typer

# Copy source + cài chính package.
COPY src ./src
COPY scripts ./scripts
COPY sample ./sample
RUN uv pip install --python /opt/venv --no-deps .

# ---- Stage 2: runtime ----
FROM python:3.12-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PHOVIET_INPUT_DIR=sample \
    PHOVIET_OUTPUT_DIR=/data/out

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY --from=builder /app/scripts ./scripts
COPY --from=builder /app/sample ./sample

# Người dùng non-root cho an toàn.
RUN useradd --create-home --uid 10001 etl && mkdir -p /data/out && chown -R etl /data
USER etl

ENTRYPOINT ["python", "-m", "phoviet_etl.cli"]
CMD ["--input", "sample", "--out", "/data/out", "--report"]
