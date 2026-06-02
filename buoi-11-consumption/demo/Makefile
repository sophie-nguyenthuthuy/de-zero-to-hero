# =====================================================================
# SiêuThịMini - Serving layer (Buổi 11) - Makefile
# =====================================================================
# Mục tiêu chính (KHÔNG cần Docker):
#   make local   -> dựng star schema + marts trong DuckDB
#   make test    -> chạy test KPI/semantic (target chính xác)
#   make lint    -> kiểm tra style bằng ruff
#   make api     -> chạy FastAPI phục vụ mart
# Stack đầy đủ (cần Docker):
#   make up / down  -> ClickHouse + Metabase
#   make load-ch / marts-ch -> nạp dim/fact & dựng mart trên ClickHouse
# =====================================================================

SHELL := /bin/bash
PY ?= python3
VENV := .venv
VPY := $(VENV)/bin/python
VPIP := $(VENV)/bin/pip
SRC := src

export PYTHONPATH := $(SRC)

.DEFAULT_GOAL := help

# ----- Bootstrap venv + deps (idempotent) -----
$(VENV)/.installed: requirements.txt
	$(PY) -m venv $(VENV)
	$(VPIP) install --quiet --upgrade pip
	$(VPIP) install --quiet -r requirements.txt
	@touch $(VENV)/.installed

.PHONY: setup
setup: $(VENV)/.installed ## Tạo venv và cài dependencies

# ----- DuckDB local (fallback, target chạy được không cần Docker) -----
.PHONY: local
local: setup ## Dựng star schema + marts trong DuckDB (no Docker)
	$(VPY) -m serving.build_duckdb

.PHONY: data
data: setup ## Chỉ sinh dữ liệu bán hàng VN ra CSV/Parquet
	$(VPY) -m serving.generate_data

.PHONY: api
api: setup ## Chạy FastAPI phục vụ mart (http://127.0.0.1:8000/docs)
	$(VENV)/bin/uvicorn serving.query_api:app --host 127.0.0.1 --port 8000 --reload

# ----- Chất lượng -----
.PHONY: test
test: setup ## Chạy test (KPI marts + semantic layer)
	$(VENV)/bin/pytest -q

.PHONY: lint
lint: setup ## Lint bằng ruff
	$(VENV)/bin/ruff check src tests

.PHONY: fmt
fmt: setup ## Tự sửa lint + format
	$(VENV)/bin/ruff check --fix src tests
	$(VENV)/bin/ruff format src tests

# ----- Stack ClickHouse + Metabase (cần Docker) -----
.PHONY: up
up: ## Khởi động ClickHouse + Metabase
	docker compose up -d
	@echo "ClickHouse: http://localhost:8123  | Metabase: http://localhost:3000"

.PHONY: down
down: ## Dừng & xoá container
	docker compose down

.PHONY: ps
ps: ## Trạng thái container
	docker compose ps

.PHONY: load-ch
load-ch: ## Tạo dim/fact trên ClickHouse + nạp dữ liệu (cần stack + dữ liệu local)
	@echo ">> Tạo schema dim/fact trên ClickHouse"
	docker compose exec -T clickhouse clickhouse-client --multiquery < sql/clickhouse/01_dims.sql
	docker compose exec -T clickhouse clickhouse-client --multiquery < sql/clickhouse/02_fact_sales.sql
	@echo ">> (Tip) Nạp dữ liệu bằng clickhouse-client INSERT từ data/*.csv/parquet."

.PHONY: marts-ch
marts-ch: ## Dựng materialized views / marts trên ClickHouse
	docker compose exec -T clickhouse clickhouse-client --multiquery < sql/clickhouse/03_marts.sql

.PHONY: config-check
config-check: ## Kiểm tra cú pháp docker-compose
	docker compose config >/dev/null && echo "docker compose config OK"

# ----- Dọn dẹp -----
.PHONY: clean
clean: ## Xoá data sinh ra, cache, venv
	rm -rf data .pytest_cache .ruff_cache $(VENV)
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

.PHONY: all
all: local test lint ## Dựng DuckDB + test + lint (full local pipeline)

.PHONY: help
help: ## Hiện danh sách target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'
