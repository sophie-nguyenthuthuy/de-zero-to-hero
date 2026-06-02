# ===== NgânHàngSố — Credit Risk Pipeline (Buổi 9: Spark Batch P2) =====
# PySpark chạy LOCAL (pip đã bundle Spark, chỉ cần 1 JRE).

VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
export PYTHONPATH := src

.DEFAULT_GOAL := help

.PHONY: help
help: ## Liệt kê các lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

$(VENV): ## Tạo virtualenv
	python3 -m venv $(VENV)

.PHONY: setup
setup: $(VENV) ## Cài dependencies (pyspark, pandas, ...)
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

.PHONY: gen-data
gen-data: ## Sinh dữ liệu parquet (data nhỏ qua .env)
	$(PY) -m credit_risk.run_generate

.PHONY: run
run: ## Chạy pipeline local -> gold features + risk_scores + explain()
	$(PY) -m credit_risk.main

.PHONY: explain
explain: ## Chỉ dump physical plan của big join
	$(PY) -m credit_risk.run_explain

.PHONY: run-cluster
run-cluster: ## Chạy trên cluster docker-compose (cần docker-compose up trước)
	SPARK_MASTER=spark://localhost:7077 $(PY) -m credit_risk.main

.PHONY: test
test: ## Chạy unit test (pytest)
	$(PY) -m pytest -q

.PHONY: lint
lint: ## Lint bằng ruff
	$(PY) -m ruff check src tests

.PHONY: clean
clean: ## Xoá data/gold/cache
	rm -rf data gold spark-warehouse metastore_db derby.log .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

.PHONY: all
all: setup gen-data run test lint ## Full pipeline: setup -> gen -> run -> test -> lint
