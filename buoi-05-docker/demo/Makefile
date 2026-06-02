# Makefile - HọcMãi API (demo Buổi 5: Testing & Docker)
# Dùng `uv` nếu có, fallback về python -m. Mọi target idempotent.

PY ?= python
PIP_INSTALL := $(PY) -m pip install
IMAGE := hocmai-api:latest

# Tự dò Docker để quyết định có chạy integration hay không.
DOCKER_OK := $(shell docker info >/dev/null 2>&1 && echo yes || echo no)

.DEFAULT_GOAL := help
.PHONY: help install test test-unit test-int test-e2e cov lint type build up down ci clean all

help: ## Liệt kê các target
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Cài app + dev deps
	$(PIP_INSTALL) -U pip
	$(PIP_INSTALL) -e ".[dev]"

test-unit: ## Chạy tier UNIT (luôn chạy, không cần Docker)
	$(PY) -m pytest -m unit -q

test-int: ## Chạy tier INTEGRATION (cần Docker)
	$(PY) -m pytest -m integration -q

test-e2e: ## Chạy tier E2E (cần Docker)
	$(PY) -m pytest -m e2e -q

test: ## Unit luôn + integration/e2e nếu có Docker, kèm coverage
ifeq ($(DOCKER_OK),yes)
	@echo ">> Docker khả dụng -> chạy unit + integration + e2e (có coverage gate)"
	$(PY) -m pytest --cov=app --cov-report=term-missing
else
	@echo ">> Không có Docker -> chỉ chạy tier UNIT"
	$(PY) -m pytest -m unit -q
endif

cov: ## Báo cáo coverage (cổng 85% trong pyproject)
	$(PY) -m pytest --cov=app --cov-report=term-missing --cov-report=xml

lint: ## Lint bằng ruff
	$(PY) -m ruff check app tests
	$(PY) -m ruff format --check app tests

type: ## Kiểm tra kiểu bằng mypy
	$(PY) -m mypy app

build: ## Build Docker image multi-stage
	docker build -t $(IMAGE) .

up: ## Khởi động app + postgres bằng docker compose
	docker compose up -d --build

down: ## Dừng & xoá container
	docker compose down -v

ci: lint type ## Mô phỏng pipeline CI cục bộ (lint + type + test có coverage)
	$(PY) -m pytest --cov=app --cov-report=term-missing

clean: ## Dọn cache, coverage, __pycache__
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

all: install lint type test build ## Toàn bộ quy trình: cài, lint, type, test, build
	@echo ">> Hoàn tất: install + lint + type + test + build"
