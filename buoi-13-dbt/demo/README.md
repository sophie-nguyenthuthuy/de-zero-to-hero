# Buổi 13 — Analytics Engineering với dbt (ChợOnline)

Demo **dbt** end-to-end cho sàn TMĐT Việt Nam **ChợOnline**, chạy hoàn toàn
**local bằng DuckDB** — KHÔNG cần Docker, không cần cloud warehouse.

Bạn sẽ thấy đầy đủ "bộ công cụ" của một Analytics Engineer:
phân tầng **staging → intermediate → marts**, `source()`/`ref()`, **tests**
(generic + singular), **schema.yml docs** tiếng Việt, **snapshot (SCD2)**,
**seeds**, **macro**, **exposure**, và **dbt docs / lineage**.

---

## 1. Kiến trúc dbt (DAG theo tầng)

```
                         seeds/ (raw CSV do generate_raw.py sinh)
                         category_mapping.csv (seed tham chiếu)
                                   │
                                   ▼
   ┌─────────────────────────  SOURCES  ─────────────────────────┐
   │  choonline_raw.raw_orders / raw_order_items / raw_products   │
   │  raw_sellers / raw_buyers / raw_payments / raw_shipments     │
   │  (khai báo trong _staging.yml + freshness)                   │
   └──────────────────────────────┬──────────────────────────────┘
                                   │  source()
                                   ▼
   ┌────────────────────────── STAGING (view) ───────────────────┐
   │  stg_sellers  stg_buyers  stg_products  stg_orders           │
   │  stg_order_items  stg_payments  stg_shipments                │
   │  (làm sạch 1:1, quy đổi cents→VND bằng macro)                │
   └──────────────────────────────┬──────────────────────────────┘
                                   │  ref()
                                   ▼
   ┌──────────────────────── INTERMEDIATE (view) ────────────────┐
   │  int_order_enriched      int_seller_daily                    │
   └──────────────────────────────┬──────────────────────────────┘
                                   │  ref()
                                   ▼
   ┌──────────────────────────── MARTS (table) ──────────────────┐
   │  core/     dim_seller  dim_product  dim_buyer                │
   │            fct_orders  fct_order_items                       │
   │  finance/  mart_gmv_monthly  mart_seller_performance         │
   │            mart_cancellation                                 │
   │  marketing/mart_buyer_cohort                                 │
   └──────────────────────────────┬──────────────────────────────┘
                                   │  ref()
                                   ▼
                         EXPOSURE: dashboard_doanh_thu_choonline

   SNAPSHOT (song song): products_snapshot  ← SCD2 trên giá & trạng thái SP
```

**Vì sao phân tầng?**
- **staging**: 1 model = 1 nguồn, chỉ làm sạch (đổi kiểu, trim, đổi tên, quy đổi
  đơn vị). Không join, không logic nghiệp vụ.
- **intermediate**: ghép/biến đổi trung gian, tái sử dụng cho nhiều mart.
- **marts**: bảng cuối phục vụ phân tích (dim/fact + mart nghiệp vụ).

---

## 2. Các khái niệm dbt minh hoạ trong demo

| Khái niệm        | Ở đâu trong repo |
|------------------|------------------|
| `source()` + **freshness** | `models/staging/_staging.yml` (`choonline_raw`, `warn_after`/`error_after`) |
| `ref()`          | mọi model tầng intermediate/marts |
| **Generic tests**| `not_null`, `unique`, `accepted_values`, `relationships` trong các `*.yml` |
| **Custom generic test** | macro `positive` trong `macros/test_helpers.sql` |
| **Singular tests** | `tests/assert_gmv_non_negative.sql`, `tests/assert_order_items_match_orders.sql` |
| **schema.yml docs** | mô tả model/cột tiếng Việt trong các `*.yml` |
| **Macro**        | `macros/vnd_format.sql` (`cents_to_vnd`, `vnd_label`) |
| **Snapshot (SCD2)** | `snapshots/products_snapshot.sql` (strategy=check) |
| **Seeds**        | `seeds/category_mapping.csv` + `seeds/raw_*.csv` |
| **Exposure**     | `models/exposures.yml` (dashboard doanh thu) |
| **Package**      | `packages.yml` → `dbt_utils` |

> **Freshness**: với seed tĩnh, ngưỡng đặt rộng (`warn_after: 90 day`) để
> `dbt source freshness` không báo lỗi. Trong thực tế, đặt theo SLA nạp dữ liệu.

---

## 3. Chạy thử 60 giây

Yêu cầu: Python 3.9+ và `make`.

```bash
cd buoi-13-dbt/demo
make all          # tạo venv, cài dbt-duckdb, sinh raw, dbt build (seed+run+snapshot+test)
```

Hoặc làm tay:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_raw.py        # sinh seeds/raw_*.csv
export DBT_PROFILES_DIR=.
dbt deps                              # tải dbt_utils
dbt build                             # seed + run + snapshot + test
```

Các lệnh hữu ích khác:

```bash
make raw        # sinh lại dữ liệu thô
make build      # dbt build toàn DAG
make test       # chỉ chạy test (generic + singular)
make snapshot   # chạy snapshot SCD2
make lint       # sqlfluff lint (cài thêm bằng make deps-dev)
make clean      # xoá target/, *.duckdb, logs/
```

---

## 4. Xem tài liệu & lineage (dbt docs)

```bash
make docs       # = dbt docs generate && dbt docs serve
# Mở http://localhost:8080  -> tab "Lineage Graph" để xem DAG
```

Trong dbt docs bạn xem được: mô tả model/cột (tiếng Việt), danh sách test,
**exposure** `dashboard_doanh_thu_choonline`, và đồ thị **lineage**
source → staging → intermediate → marts → exposure.

---

## 5. Truy vấn thử kết quả (DuckDB)

Sau khi `make all`, dữ liệu nằm trong `choonline.duckdb`:

```bash
.venv/bin/python -c "import duckdb; \
print(duckdb.connect('choonline.duckdb').sql( \
\"select * from finance.mart_gmv_monthly order by order_month limit 10\"))"
```

---

## 6. Cấu trúc thư mục

```
demo/
├── dbt_project.yml      # cấu hình project, materialization theo tầng
├── profiles.yml         # profile DuckDB (DBT_PROFILES_DIR=.)
├── packages.yml         # dbt_utils
├── Makefile             # deps/raw/build/test/snapshot/docs/lint/clean/all
├── requirements*.txt    # dbt-core, dbt-duckdb (+ sqlfluff cho dev)
├── .sqlfluff            # cấu hình lint SQL
├── scripts/generate_raw.py
├── seeds/               # category_mapping.csv + raw_*.csv (sinh tự động)
├── models/
│   ├── staging/         # stg_*.sql + _staging.yml (sources + tests)
│   ├── intermediate/    # int_order_enriched, int_seller_daily
│   ├── marts/
│   │   ├── core/        # dim_*, fct_* + schema.yml
│   │   ├── finance/     # mart_gmv_monthly, mart_seller_performance, mart_cancellation
│   │   └── marketing/   # mart_buyer_cohort
│   └── exposures.yml
├── snapshots/products_snapshot.sql
├── macros/              # vnd_format.sql, test_helpers.sql (custom test `positive`)
└── tests/               # 2 singular tests
```
