# Makefile cho ETL PhởViệt (Buổi 2 - DE Zero to Hero)
# Đường chính: uv. Mọi target chạy trong môi trường uv (.venv).

UV ?= uv
RUN := $(UV) run
INPUT ?= sample
OUT ?= out

.DEFAULT_GOAL := help
.PHONY: help setup gen-data run test lint fmt typecheck clean all

help: ## Liệt kê các target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Tạo venv + cài deps (uv sync)
	$(UV) sync --extra dev

gen-data: ## Sinh dữ liệu POS mẫu vào data/
	$(RUN) python scripts/generate_sample.py --out data --days 3 --rows 300

run: ## Chạy ETL trên data/ (có report)
	$(RUN) python -m phoviet_etl.cli --input data --out $(OUT) --report

run-sample: ## Chạy ETL trên sample/ cố định (có report)
	$(RUN) python -m phoviet_etl.cli --input sample --out $(OUT) --report

test: ## Chạy pytest + coverage
	$(RUN) pytest --cov=phoviet_etl --cov-report=term-missing

lint: ## ruff check
	$(RUN) ruff check src tests scripts

fmt: ## black + ruff --fix
	$(RUN) black src tests scripts
	$(RUN) ruff check --fix src tests scripts

typecheck: ## mypy
	$(RUN) mypy

clean: ## Xoá output, cache
	rm -rf out data/*.csv data/*.jsonl .pytest_cache .ruff_cache .mypy_cache \
		htmlcov .coverage **/__pycache__

all: setup gen-data run test lint ## Chạy full flow: setup + gen + run + test + lint
	@echo "==> Hoàn tất: setup + gen-data + run + test + lint (xanh)"
