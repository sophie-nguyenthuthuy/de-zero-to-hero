# Makefile — Buổi 10: Apache Flink stream demo (NôngTrạiThôngMinh)
# Các target KHÔNG cần infra: test, lint, simulate.
# Các target cần Docker/Flink: up, down, submit, produce.

PY ?= python3
COMPOSE ?= docker compose

.PHONY: help all test lint simulate produce-stdout up down submit produce clean

help:
	@echo "Targets:"
	@echo "  make test          - chạy unit test (không cần infra)"
	@echo "  make lint          - ruff check + format --check (không cần infra)"
	@echo "  make simulate      - chạy simulator lõi streaming (không cần infra)"
	@echo "  make produce-stdout- in chuỗi sự kiện JSON-lines ra stdout"
	@echo "  make all           - test + lint + simulate"
	@echo "  --- cần Docker/Flink ---"
	@echo "  make up            - bật cluster Flink + Kafka (docker compose)"
	@echo "  make down          - tắt cluster"
	@echo "  make produce       - đẩy sự kiện vào Kafka"
	@echo "  make submit        - submit PyFlink job lên JobManager"
	@echo "  make clean         - dọn cache"

# ---- KHÔNG cần infra -------------------------------------------------------
test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

simulate:
	$(PY) -m src.streaming.simulator

produce-stdout:
	$(PY) -m src.streaming.generate_sensors --to stdout

all: test lint simulate

# ---- cần Docker/Flink ------------------------------------------------------
up:
	$(COMPOSE) up -d
	@echo "Flink UI: http://localhost:8081 | Kafka UI: http://localhost:8080"

down:
	$(COMPOSE) down -v

produce:
	$(PY) -m src.streaming.generate_sensors --to kafka \
		--bootstrap $${KAFKA_BOOTSTRAP:-localhost:9092} \
		--topic $${KAFKA_TOPIC_READINGS:-sensor-readings}

submit:
	$(COMPOSE) exec jobmanager flink run -py /opt/jobs/streaming/flink_job.py

clean:
	rm -rf .pytest_cache .ruff_cache **/__pycache__ __pycache__ \
		src/**/__pycache__ tests/**/__pycache__
