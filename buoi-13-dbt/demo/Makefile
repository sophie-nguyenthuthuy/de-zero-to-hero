# Makefile - dbt demo ChợOnline (dbt-duckdb, không cần Docker/cloud)
# ------------------------------------------------------------------
# Mọi lệnh dbt đều dùng DBT_PROFILES_DIR=. để đọc profiles.yml cạnh project.

VENV    := .venv
PY      := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip
DBT     := $(VENV)/bin/dbt
SQLFLUFF := $(VENV)/bin/sqlfluff

export DBT_PROFILES_DIR := .

.PHONY: all deps deps-dev raw seed build test snapshot docs lint clean help

## all: cài deps, sinh raw, dbt build (seed+run+snapshot+test) -> xanh
all: deps raw build

## deps: tạo venv + cài dbt-core, dbt-duckdb
deps: $(VENV)/.installed

$(VENV)/.installed: requirements.txt
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip >/dev/null
	$(PIP) install -r requirements.txt
	@touch $(VENV)/.installed
	@echo "==> Đã cài dbt-duckdb vào $(VENV)"

## deps-dev: cài thêm sqlfluff để lint
deps-dev: deps
	$(PIP) install -r requirements-dev.txt

## raw: sinh dữ liệu thô CSV vào seeds/
raw:
	$(PY) scripts/generate_raw.py

## seed: nạp seeds vào DuckDB
seed: deps
	$(DBT) deps
	$(DBT) seed

## build: deps -> seed -> run -> snapshot -> test (toàn bộ DAG)
build: deps
	$(DBT) deps
	$(DBT) build

## test: chạy toàn bộ test (generic + singular)
test: deps
	$(DBT) test

## snapshot: chạy snapshot SCD2
snapshot: deps
	$(DBT) snapshot

## docs: sinh & phục vụ tài liệu + lineage (http://localhost:8080)
docs: deps
	$(DBT) docs generate
	$(DBT) docs serve

## lint: kiểm tra style SQL bằng sqlfluff
lint: deps-dev
	$(SQLFLUFF) lint models snapshots tests

## clean: xoá target/, dbt_packages/, file duckdb
clean:
	$(DBT) clean || true
	rm -f *.duckdb *.duckdb.wal
	rm -rf logs

## help: liệt kê các target
help:
	@grep -E '^## ' $(MAKEFILE_LIST) | sed 's/## /  /'
