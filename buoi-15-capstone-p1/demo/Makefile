# DuLịchViệt — Capstone P1 (Buổi 15)
# Pipeline chạy hoàn toàn local trên DuckDB + parquet, KHÔNG cần Docker.
#
# Lệnh chính:
#   make all        -> setup + gen-sources + run + test + lint  (mục tiêu xanh)
#   make run        -> chạy toàn bộ pipeline (gen->bronze->silver->DQ->gold)
#   make test       -> chạy pytest
#   make lint       -> ruff
#   make clean      -> xoá dữ liệu sinh ra + cache

VENV    := .venv
PY      := $(VENV)/bin/python
PYTEST  := $(VENV)/bin/pytest
RUFF    := $(VENV)/bin/ruff
DLV     := $(VENV)/bin/dulichviet

# uv tạo venv + cài đặt cực nhanh; fallback sang python -m venv nếu không có uv.
UV := $(shell command -v uv 2>/dev/null)

.PHONY: all setup gen-sources ingest build dq run test lint clean help

help:
	@echo "Targets: setup gen-sources ingest build dq run test lint clean all"

setup: $(VENV)/.installed

$(VENV)/.installed: pyproject.toml
ifneq ($(UV),)
	uv venv $(VENV)
	uv pip install --python $(PY) -e ".[dev]"
else
	python3 -m venv $(VENV)
	$(PY) -m pip install -U pip
	$(PY) -m pip install -e ".[dev]"
endif
	@touch $(VENV)/.installed

# Sinh các nguồn thô (CSV/JSON/JSONL) có chèn bản ghi bẩn.
gen-sources: setup
	$(PY) -m dulichviet.sources.generate_sources

# Ingest = land raw -> bronze parquet.
ingest: setup
	$(PY) -c "from dulichviet.transforms.bronze import build_bronze; build_bronze()"

# Build silver + gold (qua pipeline đầy đủ là cách chuẩn).
build: setup
	$(PY) -c "from dulichviet.transforms.silver import build_silver; build_silver()"

# Chỉ chạy DQ gate trên silver hiện có.
dq: setup
	$(PY) -c "import pandas as pd; from dulichviet.config import SETTINGS; \
from dulichviet.quality.checks import run_quality_checks; \
s={n: pd.read_parquet(SETTINGS.silver_dir/f'{n}.parquet') for n in ['bookings','inventory','customers','reviews','payments','partner_feed']}; \
r=run_quality_checks(s); print('DQ passed=', r.passed, 'hard_failures=', r.n_hard_failures)"

# Chạy TOÀN BỘ pipeline qua orchestrator tự viết.
run: setup
	$(DLV) run

test: setup
	$(PYTEST)

lint: setup
	$(RUFF) check src tests

clean:
	rm -rf data .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

all: setup gen-sources run test lint
	@echo ""
	@echo "===================================================="
	@echo " make all XANH — DuLịchViệt Capstone P1 sẵn sàng."
	@echo "===================================================="
