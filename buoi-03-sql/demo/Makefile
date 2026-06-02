# =====================================================================
# Buổi 3 — Makefile cho demo PostgreSQL Phòng Khám An Tâm
# Mục tiêu chính: `make all` = up -> wait healthy -> init+seed ->
#                 queries -> perf -> py -> test, kết thúc xanh.
# =====================================================================

SHELL := /bin/bash

# Nạp .env nếu tồn tại, nếu không dùng mặc định khớp .env.example
-include .env
export

POSTGRES_USER ?= antam
POSTGRES_DB   ?= phongkham
POSTGRES_PORT ?= 5433
DATABASE_URL  ?= postgresql+psycopg2://$(POSTGRES_USER):antam_secret@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)
export DATABASE_URL

# docker compose v2 (ưu tiên) hoặc docker-compose v1
COMPOSE := $(shell if docker compose version >/dev/null 2>&1; then echo "docker compose"; else echo "docker-compose"; fi)
SVC     := postgres
# Chạy psql BÊN TRONG container để không cần psql trên máy host
PSQL    := $(COMPOSE) exec -T $(SVC) psql -v ON_ERROR_STOP=1 -U $(POSTGRES_USER) -d $(POSTGRES_DB)

PY ?= python3
VENV := .venv

.PHONY: help up down wait init seed queries perf py test test-sql test-py clean all env

help: ## Liệt kê target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-12s\033[0m %s\n",$$1,$$2}'

env: ## Tạo .env từ .env.example nếu chưa có
	@test -f .env || (cp .env.example .env && echo "Đã tạo .env từ .env.example")

up: env ## Khởi động Postgres + Adminer
	$(COMPOSE) up -d

down: ## Dừng container (giữ volume)
	$(COMPOSE) down

wait: ## Chờ Postgres healthy
	@echo "Chờ Postgres sẵn sàng..."
	@for i in $$(seq 1 40); do \
	  if $(COMPOSE) exec -T $(SVC) pg_isready -U $(POSTGRES_USER) -d $(POSTGRES_DB) >/dev/null 2>&1; then \
	    echo "Postgres READY"; exit 0; fi; \
	  sleep 2; \
	done; echo "Postgres KHÔNG sẵn sàng kịp"; exit 1

init: wait ## Tạo schema + index + view
	$(PSQL) -f - < sql/01_schema.sql
	$(PSQL) -f - < sql/02_indexes.sql
	$(PSQL) -f - < sql/06_views.sql
	@echo "Schema/index/view OK"

seed: wait ## Nạp dữ liệu mẫu tất định rồi refresh materialized view
	$(PSQL) -f - < sql/03_seed.sql
	$(PSQL) -c "REFRESH MATERIALIZED VIEW v_doctor_kpi;"
	@echo "Seed OK"

queries: wait ## Chạy 04_queries.sql
	$(PSQL) -f - < sql/04_queries.sql

perf: wait ## Chạy 05_performance.sql (EXPLAIN ANALYZE)
	$(PSQL) -f - < sql/05_performance.sql

$(VENV)/bin/activate: src/requirements.txt
	$(PY) -m venv $(VENV)
	$(VENV)/bin/pip install -q --upgrade pip
	$(VENV)/bin/pip install -q -r src/requirements.txt

py: $(VENV)/bin/activate wait ## Chạy Python SQLAlchemy demo
	$(VENV)/bin/python src/query_db.py

test-sql: wait ## Chạy assertion SQL
	$(PSQL) -f - < tests/test_sql.sql

test-py: $(VENV)/bin/activate wait ## Chạy pytest
	$(VENV)/bin/pytest -q tests/test_db.py

test: test-sql test-py ## Chạy cả hai bộ test

psql: wait ## Mở psql tương tác
	$(COMPOSE) exec $(SVC) psql -U $(POSTGRES_USER) -d $(POSTGRES_DB)

clean: ## Dừng + xoá volume + xoá venv
	$(COMPOSE) down -v
	rm -rf $(VENV) .pytest_cache src/__pycache__ tests/__pycache__

all: up wait init seed queries perf py test ## Toàn bộ pipeline, kết thúc xanh
	@echo ""
	@echo "================ ✅ make all HOÀN TẤT (green) ================"
