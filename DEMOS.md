# DEMOS — Giải thích toàn bộ code 16 demo end-to-end

Tài liệu này giải thích **kiến trúc và code của 16 demo project** trong khoá _Data Engineer: Zero to Hero_.
Mỗi buổi học (`buoi-XX-*/demo/`) là một project độc lập, chạy được local, độ khó tăng dần và phủ một **domain Việt Nam** khác nhau.

> Mỗi demo còn có `README.md` riêng với hướng dẫn chạy chi tiết. File này là bản tổng hợp xuyên suốt để hiểu nhanh "mỗi demo dạy gì, code tổ chức ra sao, luồng dữ liệu thế nào".

## Quy ước chung (house style)

- **Docs/comment tiếng Việt, code identifier tiếng Anh.** Dữ liệu mẫu mang màu Việt Nam (VND để dạng số nguyên, tên người/địa danh tiếng Việt).
- **Self-contained + chạy local không cần hạ tầng nặng.** Ở đâu cần warehouse/stream, demo dùng DuckDB / PySpark-local / simulator thay cho cloud.
- **Mỗi demo có `Makefile`** với các target chuẩn: `make install`, `make test`, `make run` (và `make lint`, `make fmt` ở các demo Python).
- **`data/raw/` là input mẫu (commit).** Các tầng dẫn xuất `bronze/silver/gold`, file `*.duckdb`, `*.parquet`, cache… đều **được generate lại** bằng script và bị `.gitignore`.
- Kiểm thử bằng `pytest`; lint/format bằng `ruff`; một số demo thêm `mypy`.

## Yêu cầu môi trường (bắt buộc cho một số demo)

| Demo | Yêu cầu thêm |
|------|--------------|
| Buổi 8, 9 (Spark) | Java 17 — `brew install openjdk@17`, export `JAVA_HOME=/opt/homebrew/opt/openjdk@17` |
| Buổi 9 (pandas_udf) | `setuptools>=68` trên Python 3.12+ (shim cho `distutils` đã bị gỡ) |
| Buổi 13 (dbt-duckdb) | `threads: 1` trong `profiles.yml` (DuckDB ghi đơn-luồng trên 1 file) |
| Buổi 14 (IaC) | Terraform ≥ 1.5 (`brew install hashicorp/tap/terraform`); LocalStack để chạy offline |

---

# Phase 1 — Engineering Foundations

## Buổi 1 — Logistics "GiaoNhanh" (Bash pipeline)

**Domain:** Giao nhận hàng / bưu kiện. **Dạy:** Linux, shell scripting, pipe text-processing, cron, Makefile.

**Luồng dữ liệu:** `generate_logs.sh` sinh log đơn hàng → `ingest.sh` gom về `data/` → `transform.sh` làm sạch & tính toán (grep/awk/sed) → `report.sh` xuất báo cáo. `pipeline.sh` orchestrate toàn bộ; `cron/giaonhanh.cron` lịch chạy định kỳ.

**Code chính:**
- `bin/lib/common.sh` — hàm dùng chung (log, kiểm tra file, set -euo pipefail).
- `bin/ingest.sh`, `bin/transform.sh`, `bin/report.sh` — 3 stage ETL bằng pure shell.
- `pipeline.sh` — chạy tuần tự 4 stage, fail-fast.
- `sample/orders_sample.psv` — dữ liệu mẫu (pipe-separated, đơn hàng VN).
- `tests/test_pipeline.sh` — self-check PASS/FAIL toàn pipeline.

**Chạy:** `make run` (chạy pipeline) · `make test`.

## Buổi 2 — F&B POS "PhởViệt" (Python ETL)

**Domain:** Điểm bán hàng quán ăn. **Dạy:** Python ETL phân tầng, pydantic v2, pattern `Result[T]`, đóng gói Docker.

**Kiến trúc layered:** `extractors → transformers → loaders`, ghép bởi `pipeline.py`, expose qua `cli.py` (argparse).
- `extractors/` — `base.py` (giao diện), `csv_extractor.py`, `jsonl_extractor.py` (đọc 2 nguồn POS khác format).
- `transformers/sale_transformer.py` — validate/clean/enrich đơn bán (chuẩn hoá tiền VND, bỏ bản ghi lỗi).
- `loaders/` — `parquet_loader.py` (ghi parquet, partition), `report_loader.py` (JSON report).
- `models.py` — pydantic models cho đơn hàng; `result.py` — `Result[T]` để truyền lỗi không-throw.
- `config.py` — cấu hình qua pydantic-settings.
- `scripts/generate_sample.py` — sinh dữ liệu mẫu.

**Chạy:** `make run` hoặc `python -m phoviet_etl.cli --input sample/pos_q1.csv ...`. Có `Dockerfile`. Test: 6 module (`test_extractors/transformer/models/pipeline/cli`).

## Buổi 3 — Healthcare "Phòng Khám An Tâm" (PostgreSQL & SQL)

**Domain:** Phòng khám. **Dạy:** thiết kế schema, index strategy, window functions, EXPLAIN ANALYZE, kết nối Python↔PG.

**Code chính (`sql/` chạy theo thứ tự):**
- `01_schema.sql` — DDL bệnh nhân/lịch khám/đơn thuốc, CHECK constraint, FK. Cột `age_years` là **GENERATED column** dùng `age(TIMESTAMP …, birth_date::timestamp)` ép đúng overload **immutable** (bug đã sửa: bản `age(DATE,…)` là `stable` nên Postgres từ chối).
- `02_indexes.sql` — index thường/composite/partial.
- `03_seed.sql` — dữ liệu VN (tên bệnh nhân, VND viện phí).
- `04_queries.sql` — JOIN, aggregate, window (RANK/running total).
- `05_performance.sql` — EXPLAIN ANALYZE + ANALYZE + `pg_stat_user_indexes`.
- `06_views.sql` — view tổng hợp.
- `src/query_db.py` — SQLAlchemy 2.0 (engine pooling, `read_sql`, transaction `engine.begin()`).

**Chạy:** `docker-compose up` (Postgres 16) rồi `make run`. Test: `tests/test_db.py` + `tests/test_sql.sql`.

## Buổi 4 — Fintech ví điện tử "ViVí" (FastAPI)

**Domain:** Ví điện tử / chuyển tiền. **Dạy:** REST API, JWT auth, Pydantic v2, service layer, load test.

**Kiến trúc app/:**
- `core/` — `config.py` (pydantic-settings), `database.py` (SQLAlchemy), `security.py` (JWT, OAuth2, bcrypt).
- `models/` — `user`, `wallet`, `transaction`, `merchant` (SQLAlchemy).
- `schemas/` — `auth`, `wallet` (request/response Pydantic).
- `routers/` — `auth`, `wallets`, `transfers`, `merchants`, `admin`.
- `services/wallet_service.py` — nghiệp vụ chuyển tiền (kiểm tra số dư, atomic, ghi transaction).
- `seed.py` — nạp dữ liệu khởi tạo; `main.py` — app factory + CORS.
- `load/locustfile.py` — kịch bản load test (2 user class).

**Chạy:** `docker-compose up` rồi `make run`; `make load` để Locust. Test: `test_auth/test_transfer/test_wallets`.

## Buổi 5 — EdTech "HọcMãi" (Testing & Docker)

**Domain:** Học trực tuyến. **Dạy:** test pyramid (unit/integration/e2e), Docker multi-stage, CI, pre-commit.

**Code chính:**
- `app/` — FastAPI: `routers/` (`courses`, `enrollments`, `progress`), `services/enroll_service.py` + `exceptions.py`, `models.py` (dùng `StrEnum` cho `EnrollmentStatus`, `datetime.now(UTC)`), `db.py`, `config.py`.
- **Test pyramid** trong `tests/`:
  - `unit/` — `test_rules.py`, `test_enroll_service_mock.py` (mock thuần).
  - `integration/` — `test_api.py`, `test_repositories.py` (DB thật qua testcontainers `[postgres]`).
  - `e2e/` — `test_full_flow.py`.
  - `factories.py` — factory dựng test data.
- `.github/workflows/ci.yml`, `.pre-commit-config.yaml`, `docker-compose.test.yml`.

**Lưu ý kỹ thuật:** đã gỡ `pytest-freezegun` vì Python 3.13 bỏ `distutils`; `ruff` ignore `B008` (idiom `Depends()` của FastAPI).

**Chạy:** `make test` (chia `test-unit/test-integration/test-e2e`).

---

# Phase 2 — Streaming, Lakehouse & Big Data

## Buổi 6 — Ride-hailing "XeÔm" (Kafka CDC / Debezium)

**Domain:** Gọi xe. **Dạy:** Change Data Capture, Debezium envelope, Kafka producer/consumer.

**Luồng:** Postgres (`sql/01_schema.sql` + `02_seed.sql`) → Debezium source connector (`connectors/pg-source-debezium.json`, đăng ký bằng `register.sh`) → Kafka → `consumer.py` xử lý.
**Code `src/cdc/`:** `producer.py`, `consumer.py`, `sink.py`, `models.py`, `config.py`.
**Test:** `test_envelope.py` (giải mã envelope `c/u/d` + bản unwrapped), `test_consumer_logic.py`; fixtures `trip_create/complete/cancel/delete/unwrapped.json`.

**Chạy:** `docker-compose up` (PG + Kafka + Connect) → `register.sh` → `make run`.

## Buổi 7 — Proptech "NhàTốt" (Lakehouse: DuckDB / Iceberg / Trino)

**Domain:** Bất động sản (tin đăng). **Dạy:** kiến trúc medallion (bronze/silver/gold), Iceberg table, query qua Trino, engine trừu tượng.

**Code `src/lakehouse/`:**
- `engine.py` — abstraction DuckDB (có `close()` đánh dấu `# noqa: B027`).
- `spark_session.py` — Spark cho ghi Iceberg.
- `bronze.py / silver.py / gold.py` — 3 tầng medallion; `transforms.py` logic làm sạch/tổng hợp.
- `generate_listings.py` — sinh tin đăng mẫu; `query.py` — truy vấn gold.
- `conf/spark/spark-defaults.conf`, `conf/trino/catalog/iceberg.properties`.

**Test:** `test_silver_logic`, `test_gold_logic` (dùng `zip(..., strict=True)`), `test_duck_engine`.
**Chạy:** `make run` (local DuckDB) hoặc `docker-compose up` cho full Trino+Iceberg.

## Buổi 8 — Telco CDR "ViettelX" (Spark batch P1)

**Domain:** Viễn thông (bản ghi cuộc gọi — CDR). **Dạy:** PySpark batch, job phân tách ingest/enrich/aggregate.

**Code `src/cdr_batch/`:** `spark_session.py`, `generate_cdr.py`, `config.py`, và `jobs/`:
- `ingest.py` — đọc CDR thô.
- `enrich.py` — join với `subscribers` (gắn gói cước, vùng).
- `aggregate.py` — tổng hợp theo thuê bao/thời gian.
- `main.py` — pipeline driver.
**Sample:** `cdr_tiny.csv`, `subscribers_tiny.csv`.
**Test:** `test_enrich`, `test_aggregate` (Spark local).
**Chạy:** cần Java 17. `make run`. Có `Dockerfile` + `docker-compose.yml`.

## Buổi 9 — Banking credit-risk "NgânHàngSố" (Spark batch P2)

**Domain:** Ngân hàng số / chấm điểm rủi ro tín dụng. **Dạy:** feature engineering Spark, `pandas_udf`, EXPLAIN plan.

**Code `src/credit_risk/`:**
- `features/` — `transaction_features.py`, `loan_features.py`, `join_pipeline.py`, `risk_score.py`, `udfs.py` (vectorized UDF).
- `generate_data.py` + `run_generate.py` — sinh `customers/loans/transactions`.
- `main.py` — chạy full feature pipeline; `run_explain.py` — in physical plan.
**Test:** `test_transaction_features`, `test_join_pipeline`, `test_risk_score`.
**Lưu ý:** thêm dependency `setuptools>=68` (py3.12+) vì `pandas_udf` của PySpark còn import `distutils`.
**Chạy:** cần Java 17. `make run`.

## Buổi 10 — Agritech IoT "NôngTrạiThôngMinh" (Flink streaming)

**Domain:** Nông nghiệp thông minh (cảm biến IoT). **Dạy:** stream processing, windowing, watermark.

**Code `src/streaming/`:**
- `models.py` — model sự kiện cảm biến; `_to_epoch_ms` chỉ ép giá trị trong **dải epoch-giây** `1e9 ≤ v < 1e12` về ms, để nguyên ms thật và ts tương đối nhỏ (bug đã sửa).
- `windowing.py` — gom cửa sổ (tumbling/sliding) + tính trung bình.
- `simulator.py`, `generate_sensors.py` — phát luồng sự kiện giả lập.
- `flink_job.py` — PyFlink job; `config.py`; `conf/flink-conf.yaml`.
**Test:** `test_models`, `test_windowing` + `fixtures/sequences.py`.
**Chạy:** `make run` (simulator local) hoặc `docker-compose up` (Flink cluster).

---

# Phase 3 — Analytics Engineering, Orchestration & DataOps

## Buổi 11 — Retail "SiêuThịMini" (Consumption / Serving layer)

**Domain:** Bán lẻ siêu thị mini. **Dạy:** star schema, mart, semantic layer, BI (Metabase).

**Code:**
- `sql/duckdb/build_star.sql` — dựng star schema (dim + fact) trong DuckDB.
- `sql/clickhouse/` — `01_dims`, `02_fact_sales`, `03_marts` (phương án ClickHouse).
- `src/serving/` — `generate_data.py` (`zip(strict=True)`), `build_duckdb.py`, `query_api.py` (API truy vấn), `semantic.py` (semantic/metric layer), `config.py`.
- `dashboards/metabase_setup.md` — hướng dẫn kết nối Metabase.
**Test:** `test_marts`, `test_semantic`.
**Chạy:** `make run` (DuckDB) · `docker-compose up` cho ClickHouse + Metabase.

## Buổi 12 — Insurance "BảoHiểmAn" (Orchestration / Lineage / DQ)

**Domain:** Bảo hiểm (hồ sơ bồi thường — claims). **Dạy:** Airflow DAG, data quality, lineage.

**Code:**
- `dags/claims_pipeline.py` — Airflow DAG.
- `src/claims/tasks/` — `ingest`, `validate`, `enrich`, `aggregate`, `anomaly` (mỗi task 1 bước).
- `quality/expectations.py` — bộ kỳ vọng DQ (kiểu Great Expectations).
- `src/claims/lineage.py` — vẽ data lineage; `run_local.py` — chạy DAG không cần Airflow; `generate_claims.py` — sinh hồ sơ.
**Test:** `test_validate`, `test_aggregate`, `test_anomaly`.
**Chạy:** `make run` (local runner) hoặc `docker-compose up` (Airflow). `ruff` ignore `E741/E501`.

## Buổi 13 — Marketplace "ChợOnline" (dbt-duckdb)

**Domain:** Sàn thương mại điện tử. **Dạy:** analytics engineering với dbt — staging→intermediate→marts, snapshot SCD2, test, macro.

**Code dbt:**
- `seeds/raw_*.csv` — dữ liệu nguồn (buyers/sellers/products/orders/order_items/payments/shipments) + `category_mapping.csv`. `scripts/generate_raw.py` sinh seed.
- `models/staging/stg_*.sql` — chuẩn hoá 7 nguồn.
- `models/intermediate/` — `int_order_enriched`, `int_seller_daily`.
- `models/marts/core/` — `dim_buyer/product/seller`, `fct_orders`, `fct_order_items`.
- `models/marts/finance/` — `mart_gmv_monthly`, `mart_seller_performance`, `mart_cancellation`.
- `models/marts/marketing/mart_buyer_cohort.sql`.
- `snapshots/products_snapshot.sql` — SCD Type 2 cho sản phẩm.
- `macros/generate_schema_name.sql` — **override** để dùng thẳng tên schema (`raw`/`staging`/`core`) thay vì `<target>_<schema>`; `vnd_format.sql`, `test_helpers.sql`.
- `tests/assert_gmv_non_negative.sql`, `assert_order_items_match_orders.sql` — singular test.
- `packages.yml` (dbt_utils), `exposures.yml`, lint `.sqlfluff`.
**Lưu ý:** `profiles.yml` **threads=1** (DuckDB 1 file, threads>1 gây race "table does not exist").
**Chạy:** `make build` (= `dbt seed && dbt run && dbt test`), `DBT_PROFILES_DIR=.`.

## Buổi 14 — Energy "ĐiệnLực" (IaC / DataOps)

**Domain:** Điện lực (đồng hồ đo công tơ). **Dạy:** Terraform module hoá, multi-env, policy-as-code, CI/CD.

**Code:**
- `terraform/modules/` — `network`, `storage`, `ingestion`, `database` (mỗi module có `main/variables/outputs`).
- `terraform/main.tf` + `versions.tf` + `variables.tf` + `outputs.tf` — root wiring.
- `terraform/envs/` — `dev.tfvars`, `staging.tfvars`, `prod.tfvars`.
- `terraform/modules/database/init/01_marts.sql` — schema khởi tạo.
- `policies/meter_policy.rego` — OPA policy (policy-as-code).
- `app/` — `generate_meters.py`, `ingest_meters.py`, `Dockerfile` (workload nạp số liệu công tơ).
- `.github/workflows/ci.yml` + `cd.yml`, `.tflint.hcl`.
**Test:** `tests/terraform_validate.sh`, `tests/test_ingest.py`.
**Chạy:** Terraform ≥1.5 + LocalStack (offline). `make plan` / `make apply`. Đã chạy `terraform fmt`.

---

# Phase 4 — Capstone (Tourism "DuLịchViệt")

## Buổi 15 — Capstone P1 (Batch end-to-end)

**Domain:** Du lịch (booking tour/khách sạn). **Dạy:** ráp toàn bộ — ingest → medallion → DQ gate → orchestration → warehouse.

**Code `src/dulichviet/`:**
- `sources/` — `extractors.py` (đọc CSV/JSON/JSONL từ `data/raw/`), `generate_sources.py` (sinh nguồn: bookings/payments/customers/inventory/reviews/partner_feed).
- `transforms/` — `bronze.py`, `silver.py`, `gold.py` (medallion).
- `quality/checks.py` — DQ rule **hard/soft**: schema, not_null, range, referential, freshness. Hard fail → **chặn gold**. (Đã thêm guard kiểm tra cột tồn tại trước khi check referential để tránh `KeyError`.)
- `orchestration/` — `dag.py` (định nghĩa phụ thuộc), `pipeline.py`, `runner.py` (chạy theo thứ tự topo, dừng nếu DQ gate fail).
- `warehouse.py` — nạp gold vào DuckDB; `cli.py` — entrypoint.
- `sql/` — 6 truy vấn gold: `gmv_by_destination_month`, `aov`, `top_tours`, `occupancy_by_item`, `customer_cohort`, `review_sentiment`.
**Test:** `test_silver`, `test_gold`, `test_quality`, `test_runner`.
**Chạy:** `make run` (sinh data → pipeline → warehouse). Bad records bị tách sang `data/quarantine/`.

## Buổi 16 — Capstone P2 (Streaming + Serving — Demo Day)

**Domain:** Du lịch (mở rộng P1 sang real-time + phục vụ). **Dạy:** kết hợp batch + streaming + serving API + dashboard + lineage.

**Code `src/dulichviet/`:**
- `batch/` — `generate_sources.py`, `pipeline.py` (tái dùng medallion từ P1).
- `streaming/` — `events.py` (model sự kiện), `producer.py` (phát booking real-time), `processor.py` (windowed KPI), `run_stream.py`.
- `serving/` — `api.py` (FastAPI phục vụ KPI), `dashboard.html` (dashboard tĩnh đọc API).
- `orchestration/` — `dag.py`, `runner.py`; `quality/checks.py` — DQ; `lineage.py` — sinh `data/lineage.json`.
- `cli.py` — entrypoint thống nhất (batch/stream/serve).
**Test:** `test_silver_gold`, `test_quality`, `test_processor`, `test_api`, `test_runner`.
**Chạy:** `make run` (batch) · `make stream` (producer+processor) · `make serve` (API + dashboard) hoặc `docker-compose up`.

---

## Cách dùng nhanh bất kỳ demo nào

```bash
cd buoi-XX-*/demo
make install      # tạo venv + cài dependency (uv/pip)
make test         # chạy test
make run          # chạy pipeline / khởi động service
make lint fmt     # ruff check + format (demo Python)
```

Demo nào cần hạ tầng (Postgres/Kafka/Spark/Flink/ClickHouse/Trino/Airflow/Terraform) đều có `docker-compose.yml` kèm theo; bản local-only (DuckDB/simulator) chạy được ngay không cần Docker.
