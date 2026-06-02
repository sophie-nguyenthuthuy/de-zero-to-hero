# Makefile — ViettelX CDR batch (Buổi 8: Spark Batch Part 1)
# Mục tiêu: `make all` chạy xanh chỉ với PySpark local (cần JRE, không cần cụm).

SHELL := /bin/bash
VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
RUFF := $(VENV)/bin/ruff

# Tham số sinh dữ liệu "nhỏ" cho make all / make run (nhanh, ~50k dòng)
ROWS ?= 50000
SUBS ?= 5000
DAYS ?= 3

export PYTHONPATH := src

.PHONY: help setup gen-data gen-data-big run run-cluster test lint clean all

help:
	@echo "Targets:"
	@echo "  setup        - tạo venv + cài pyspark/loguru + dev deps"
	@echo "  gen-data     - sinh CDR nhỏ ($(ROWS) dòng) -> data/"
	@echo "  gen-data-big - sinh CDR ~500k dòng (mặc định config)"
	@echo "  run          - chạy pipeline local (ingest->enrich->aggregate)"
	@echo "  run-cluster  - chạy job qua docker-compose Spark (master+worker)"
	@echo "  test         - pytest (SparkSession local)"
	@echo "  lint         - ruff check"
	@echo "  clean        - xoá data/output/cache"
	@echo "  all          - setup + gen-data nhỏ + run + test + lint"

setup:
	python3 -m venv $(VENV)
	$(PIP) install --quiet --upgrade pip
	$(PIP) install --quiet -e ".[dev]"
	@echo "OK: đã cài pyspark (kèm Spark) + loguru + pytest + ruff"

gen-data:
	$(PY) -m cdr_batch.generate_cdr --rows $(ROWS) --subs $(SUBS) --days $(DAYS)

gen-data-big:
	$(PY) -m cdr_batch.generate_cdr

run:
	$(PY) -m cdr_batch.jobs.main --stage all --show

run-cluster:
	docker compose up --build --abort-on-container-exit

test:
	$(PYTEST)

lint:
	$(RUFF) check src tests

clean:
	rm -rf data output gold spark-warehouse metastore_db derby.log \
	       .pytest_cache .ruff_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

all: setup gen-data run test lint
	@echo ">>> make all: XANH <<<"
