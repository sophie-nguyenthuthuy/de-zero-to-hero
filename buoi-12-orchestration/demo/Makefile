# Makefile — BảoHiểmAn claims pipeline (Buổi 12: Orchestration + Lineage + DQ)
# Mục tiêu: `make run-local && make test && make lint` chạy được KHÔNG cần Docker/Airflow.

PY ?= python3
PIP ?= $(PY) -m pip
SRC := src
PKG := claims
export PYTHONPATH := $(CURDIR)/$(SRC):$(CURDIR)

.DEFAULT_GOAL := help
.PHONY: help up down init trigger run-local run-clean dq test lint clean all gen

help: ## Liệt kê các target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

## --- Local (KHÔNG cần Docker) ------------------------------------------------
gen: ## Sinh dữ liệu mẫu (có bản ghi bẩn) ra data/raw
	$(PY) -m $(PKG).generate_claims

run-local: ## Chạy toàn pipeline tuần tự (no Airflow), dữ liệu có bản ghi bẩn
	$(PY) -m $(PKG).run_local

run-clean: ## Chạy pipeline với dữ liệu sạch (DQ gate PASS)
	$(PY) -m $(PKG).run_local --clean

dq: ## Chạy declarative DQ suite (expectations) và in kết quả
	$(PY) -m quality.expectations

test: ## Chạy unit test (pytest)
	$(PY) -m pytest -q

lint: ## Lint (ruff nếu có, fallback py_compile)
	@if $(PY) -m ruff --version >/dev/null 2>&1; then \
		$(PY) -m ruff check $(SRC) dags quality tests ; \
	else \
		echo "ruff không có -> fallback py_compile (kiểm tra cú pháp)"; \
		$(PY) -m compileall -q $(SRC) dags quality tests ; \
	fi

all: lint test run-local ## lint + test + run-local

## --- Docker / Airflow / Marquez (cần Docker) ---------------------------------
up: ## Bật stack (airflow + postgres + marquez)
	docker compose up -d

down: ## Tắt stack
	docker compose down

init: ## Khởi tạo Airflow DB + user (chạy 1 lần)
	docker compose up airflow-init

trigger: ## Trigger DAG claims_pipeline trong Airflow
	docker compose exec airflow-scheduler airflow dags trigger claims_pipeline

config: ## Kiểm tra docker-compose hợp lệ
	docker compose config >/dev/null && echo "docker-compose OK"

clean: ## Xoá dữ liệu sinh ra + cache
	rm -rf data __pycache__ .pytest_cache .ruff_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
