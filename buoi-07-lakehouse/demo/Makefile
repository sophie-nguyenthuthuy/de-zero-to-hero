# =============================================================================
# NhàTốt Lakehouse — Makefile
#   Hai luồng:
#     * COMPOSE (đầy đủ): make up -> init-bucket -> generate -> bronze/silver/gold -> query
#     * LOCAL (không Docker): make local   (PySpark+Iceberg nếu có, không thì DuckDB+Parquet)
# =============================================================================

# Ưu tiên python của venv nếu có
PY ?= python3
SPARK_EXEC := docker compose exec -T spark python -m

.DEFAULT_GOAL := help
.PHONY: help up down init-bucket generate bronze silver gold query test lint clean all local local-spark logs ps compose-config setup

help: ## In danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Hạ tầng Docker
# ---------------------------------------------------------------------------
up: ## Bật stack (minio + iceberg-rest + spark + trino)
	docker compose up -d
	@echo "MinIO console: http://localhost:9001 | Trino: http://localhost:8080"

down: ## Tắt stack
	docker compose down

ps: ## Trạng thái container
	docker compose ps

logs: ## Xem log (theo dõi)
	docker compose logs -f --tail=100

compose-config: ## Validate docker-compose.yml
	docker compose config >/dev/null && echo "docker-compose.yml HỢP LỆ"

init-bucket: ## Tạo bucket warehouse trên MinIO (chạy lại nếu cần)
	docker compose run --rm mc

# ---------------------------------------------------------------------------
# Medallion trên COMPOSE (exec vào container spark)
# ---------------------------------------------------------------------------
bronze: ## (compose) Nạp raw -> bronze Iceberg
	$(SPARK_EXEC) lakehouse.bronze
silver: ## (compose) Làm sạch + MERGE upsert -> silver Iceberg
	$(SPARK_EXEC) lakehouse.silver
gold: ## (compose) Tổng hợp -> gold Iceberg
	$(SPARK_EXEC) lakehouse.gold

query: ## (compose) Vài câu Trino mẫu (cần trino CLI trong container)
	@docker compose exec -T trino trino --catalog iceberg --execute \
		"SHOW SCHEMAS FROM iceberg; SELECT * FROM iceberg.gold.count_by_property_type;" \
		|| echo "Thử: docker compose exec trino trino --catalog iceberg"

# ---------------------------------------------------------------------------
# LUỒNG LOCAL (không Docker) — generate -> bronze -> silver -> gold trên ổ cứng
# ---------------------------------------------------------------------------
generate: ## (local) Sinh dữ liệu nguồn VN vào ./data
	cd $(CURDIR) && PYTHONPATH=src $(PY) -m lakehouse.generate_listings

local: ## (local) Chạy TOÀN BỘ medallion không Docker (auto: spark->duckdb)
	cd $(CURDIR) && PYTHONPATH=src LAKEHOUSE_ENGINE=$${LAKEHOUSE_ENGINE:-auto} $(PY) -m lakehouse.generate_listings
	cd $(CURDIR) && PYTHONPATH=src LAKEHOUSE_ENGINE=$${LAKEHOUSE_ENGINE:-auto} $(PY) -m lakehouse.bronze
	cd $(CURDIR) && PYTHONPATH=src LAKEHOUSE_ENGINE=$${LAKEHOUSE_ENGINE:-auto} $(PY) -m lakehouse.silver
	cd $(CURDIR) && PYTHONPATH=src LAKEHOUSE_ENGINE=$${LAKEHOUSE_ENGINE:-auto} $(PY) -m lakehouse.gold

local-spark: ## (local) Ép dùng PySpark+Iceberg cho luồng local
	$(MAKE) local LAKEHOUSE_ENGINE=spark

local-query: ## (local) In các bảng gold từ warehouse cục bộ
	cd $(CURDIR) && PYTHONPATH=src $(PY) -m lakehouse.query

# ---------------------------------------------------------------------------
# Chất lượng
# ---------------------------------------------------------------------------
test: ## Chạy pytest (không cần Docker)
	cd $(CURDIR) && PYTHONPATH=src $(PY) -m pytest

lint: ## Chạy ruff
	cd $(CURDIR) && $(PY) -m ruff check src tests

setup: ## Cài dependency (pip install -e .[dev])
	$(PY) -m pip install -e ".[dev]"

all: generate bronze silver gold ## (compose) full pipeline sau khi `make up && make init-bucket`

clean: ## Xoá warehouse local + dữ liệu sinh ra + cache
	rm -rf _warehouse data .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
	@echo "Đã dọn."
