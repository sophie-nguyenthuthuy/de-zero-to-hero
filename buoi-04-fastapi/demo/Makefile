# ViVí - Makefile tiện ích. Mặc định dùng python hệ thống cho test/lint (DB SQLite).
# Các lệnh docker (up/down/logs/migrate/seed/load) cần Docker.

PY ?= python3
PIP ?= $(PY) -m pip
COMPOSE ?= docker compose

.PHONY: help install up down logs migrate seed test load lint clean all

help:           ## Liệt kê lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

install:        ## Cài dependencies (gồm dev)
	$(PIP) install -e ".[dev]"

up:             ## Khởi động stack (api + postgres) bằng docker
	$(COMPOSE) up --build -d

down:           ## Dừng & xoá container
	$(COMPOSE) down

logs:           ## Xem log api
	$(COMPOSE) logs -f api

migrate:        ## Tạo bảng trong DB (chạy create_all qua seed module)
	$(COMPOSE) exec api python -m app.seed

seed:           ## Seed dữ liệu mẫu vào DB đang chạy
	$(COMPOSE) exec api python -m app.seed

test:           ## Chạy pytest (DB SQLite in-memory, không cần docker)
	SEED_ON_STARTUP=0 $(PY) -m pytest

load:           ## Chạy Locust (cần api đang chạy ở :8000)
	$(PY) -m locust -f load/locustfile.py --host http://localhost:8000

lint:           ## Kiểm tra code bằng ruff
	$(PY) -m ruff check app tests load

clean:          ## Xoá cache/artefact
	rm -rf .pytest_cache .ruff_cache __pycache__ */__pycache__ */*/__pycache__ *.db
	$(COMPOSE) down -v 2>/dev/null || true

all: test lint  ## Mục tiêu CI: test + lint (kết thúc xanh nếu OK)
	@echo "==> make all OK: tests + lint passed"
