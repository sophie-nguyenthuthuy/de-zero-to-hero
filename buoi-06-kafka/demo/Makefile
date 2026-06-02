# =====================================================================
# Buổi 6 — Makefile cho demo Kafka + CDC (XeÔm)
# `make test` và `make lint` chạy ĐƯỢC mà KHÔNG cần Docker/cluster.
# =====================================================================
SHELL := /bin/bash
COMPOSE ?= docker compose
PYTHON ?= python3
TRIPS ?= 12

.DEFAULT_GOAL := help
.PHONY: help up down register topics produce consume test lint clean all logs compose-config status

help: ## Hiện danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

up: ## Khởi động toàn bộ hạ tầng (postgres, kafka, connect, schema-registry, kafka-ui)
	$(COMPOSE) up -d
	@echo ">> Đợi healthcheck... xem: make status"

down: ## Dừng và xoá container (giữ volume)
	$(COMPOSE) down

clean: ## Dừng + xoá volume + xoá cache test/lint
	$(COMPOSE) down -v || true
	rm -rf .pytest_cache .ruff_cache **/__pycache__ src/**/__pycache__ *.parquet

register: ## Đăng ký Debezium connector (idempotent)
	chmod +x connectors/register.sh
	./connectors/register.sh

topics: ## Liệt kê topic Kafka
	$(COMPOSE) exec kafka kafka-topics --bootstrap-server localhost:9092 --list

produce: ## Mô phỏng app: tạo/chuyển trạng thái trip vào Postgres (CDC bắt)
	PYTHONPATH=src $(PYTHON) -m cdc.producer

consume: ## Chạy consumer materialize trip_summary + revenue theo quận
	PYTHONPATH=src $(PYTHON) -m cdc.consumer

logs: ## Xem log connect (nơi Debezium chạy)
	$(COMPOSE) logs -f connect

status: ## Trạng thái container + healthcheck
	$(COMPOSE) ps

compose-config: ## Validate docker-compose.yml
	$(COMPOSE) config -q && echo "compose OK"

test: ## Chạy unit test (KHÔNG cần cluster)
	PYTHONPATH=src $(PYTHON) -m pytest

lint: ## Chạy ruff (KHÔNG cần cluster)
	ruff check src tests
	ruff format --check src tests

all: test lint ## test + lint
