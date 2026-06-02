# DuLịchViệt — Capstone Part 2 (Buổi 16 / Demo Day)
# Đường chạy CHÍNH: cục bộ, không cần Docker. docker-compose là đường nâng cao tuỳ chọn.

PY ?= python3
PORT ?= 8000
HOST ?= 127.0.0.1
PKG := dulichviet

.DEFAULT_GOAL := help

.PHONY: help setup gen batch stream serve dashboard run-all test lint clean all demo

help: ## Liệt kê các target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Cài gói (editable + dev) bằng pip
	$(PY) -m pip install -e ".[dev]"

gen: ## Sinh dữ liệu nguồn
	$(PY) -m dulichviet.cli gen

batch: ## Chạy bronze/silver/gold + export marts
	$(PY) -m dulichviet.cli batch

stream: ## Chạy stream snapshot, in live KPI ra console
	$(PY) -m dulichviet.cli stream

run-all: ## Chạy DAG orchestrator đầu-cuối (gen->batch->dq->stream->serving)
	$(PY) -m dulichviet.cli run-all

serve: ## Bật FastAPI tại http://$(HOST):$(PORT)
	$(PY) -m dulichviet.cli serve --host $(HOST) --port $(PORT)

dashboard: ## In hướng dẫn mở dashboard
	@echo "Bật API:  make serve"
	@echo "Mở:       http://$(HOST):$(PORT)/   (dashboard HTML)"
	@echo "API JSON: http://$(HOST):$(PORT)/kpi/overview"

test: ## Chạy pytest
	$(PY) -m pytest

lint: ## Lint bằng ruff
	$(PY) -m ruff check src tests

clean: ## Xoá dữ liệu sinh ra + cache
	rm -rf data .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

all: setup run-all test lint ## setup + run-all + test + lint (xanh)
	@echo "== make all: OK =="

demo: run-all ## Demo Day: chạy toàn bộ rồi hướng dẫn mở dashboard
	@echo ""
	@echo "================ DEMO DAY READY ================"
	@echo "1) Bật API:        make serve"
	@echo "2) Mở dashboard:   http://$(HOST):$(PORT)/"
	@echo "3) KPI tổng:       http://$(HOST):$(PORT)/kpi/overview"
	@echo "4) Live KPI:       http://$(HOST):$(PORT)/live/bookings"
	@echo "Lineage:           data/lineage.json"
	@echo "================================================"
