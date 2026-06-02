# Buổi 11 — Consumption / Serving Layer · SiêuThịMini

Demo **lớp phục vụ (serving / consumption layer)** cho chuỗi mini-mart VN
**SiêuThịMini**: biến dữ liệu kho (warehouse) thành **mart nhanh, sẵn sàng cho
dashboard**. Gồm: kho phân tích cột (ClickHouse hoặc DuckDB), **mô hình sao
(star schema)**, **mart pre-aggregate**, **semantic layer** (định nghĩa metric
một chỗ), **BI tool** (Metabase) và **query API** (FastAPI).

> Triết lý serving layer: tính toán nặng làm **một lần** lúc dựng mart, để mỗi
> truy vấn dashboard/API chỉ **đọc số đã tính sẵn** → trả lời tức thì.

---

## Kiến trúc

```
        WAREHOUSE (đã sạch)                SERVING LAYER                  TIÊU THỤ
   ┌───────────────────────┐        ┌───────────────────────────┐    ┌──────────────┐
   │ raw sales / dims       │        │  STAR SCHEMA               │    │  Metabase BI │
   │ (parquet/csv, từ ETL)  │  ───▶  │  dim_* + fact_sales        │    │  (4 cards)   │
   └───────────────────────┘  load   │           │                │ ▶  ├──────────────┤
                                      │           ▼                │    │  Query API   │
                                      │  MARTS (pre-aggregate)     │    │  (FastAPI)   │
                                      │  • mart_daily_sales        │    ├──────────────┤
                                      │  • mart_top_products       │    │  Tests       │
                                      │  • mart_customer_rfm       │    │  (KPI assert)│
                                      │  • mart_basket_size        │    └──────────────┘
                                      │           ▲                │
                                      │     SEMANTIC LAYER         │
                                      │  metric = SQL (1 nguồn sự  │
                                      │  thật cho API + BI + test) │
                                      └───────────────────────────┘
   Hai backend tương đương:
     • ClickHouse + Metabase  (stack đầy đủ, Docker)  →  sql/clickhouse/*
     • DuckDB local           (fallback, KHÔNG Docker) →  sql/duckdb/build_star.sql
```

### Star schema (mô hình sao)

`fact_sales` ở giữa (grain = **1 line item** = 1 sản phẩm trong 1 đơn), nối tới
các **dimension chuẩn hoá (conformed dims)** qua **surrogate key**:

```
                       ┌──────────────┐
                       │  dim_date    │
                       │ (date_key)   │
                       └──────┬───────┘
                              │
        ┌──────────────┐      │      ┌────────────────┐
        │  dim_store   │      │      │  dim_product   │
        │ (store_key)  │──┐   │   ┌──│ (product_key)  │
        └──────────────┘  │   │   │  └────────────────┘
                          ▼   ▼   ▼
                     ┌─────────────────────┐
                     │     fact_sales      │
                     │  date_key           │
                     │  store_key          │
                     │  product_key        │
                     │  customer_key       │
                     │  employee_key       │
                     │  quantity           │  ← measures
                     │  line_amount        │
                     └─────────────────────┘
                          ▲           ▲
        ┌──────────────┐  │           │  ┌────────────────┐
        │ dim_customer │──┘           └──│  dim_employee  │
        │(customer_key)│                 │ (employee_key) │
        └──────────────┘                 └────────────────┘
```

- **surrogate key** (`*_key`): khoá nhân tạo, ổn định, tách khỏi khoá nguồn.
- **natural key** (`*_nk`): khoá gốc từ hệ nguồn (để traceability + join lúc ETL).
- `dim_customer` có member đặc biệt **"Khách vãng lai" (nk=0)** → fact luôn join
  được, không bị mất dòng (kỹ thuật "no-match member").

### Khái niệm cốt lõi

| Khái niệm | Giải thích ngắn |
|-----------|-----------------|
| **OLAP vs OLTP** | OLTP (Postgres/MySQL) tối ưu ghi từng dòng, giao dịch. OLAP (ClickHouse/DuckDB) lưu **theo cột**, nén tốt, quét/aggregate hàng triệu dòng cực nhanh cho phân tích. Serving layer là OLAP. |
| **Star schema** | Fact (số đo) ở giữa + dims (ngữ cảnh) xung quanh. Dễ hiểu, join ít, query nhanh, là chuẩn cho BI. |
| **Pre-aggregation** | Tính sẵn doanh thu/đếm theo các chiều hay dùng → dashboard không tính lại mỗi lần. DuckDB: bảng `mart_*`. ClickHouse: `AggregatingMergeTree` + materialized view tự cập nhật khi insert. |
| **Semantic layer** | Mỗi metric (revenue, aov, basket_size) định nghĩa **một lần** bằng SQL (`semantic.py`). API, test, (và dashboard) dùng chung → không "mỗi nơi tính một kiểu". |
| **RFM** | Phân khúc KH theo Recency (mua gần đây?), Frequency (mua nhiều?), Monetary (chi nhiều?) → nhóm VIP / Trung thành / Nguy cơ rời bỏ. |

---

## Chạy thử 60 giây (DuckDB — KHÔNG cần Docker)

```bash
cd buoi-11-consumption/demo
make local        # tạo venv, sinh dữ liệu, dựng star schema + marts trong DuckDB
make test         # assert KPI (doanh thu, AOV, top SP, RFM) chính xác
make lint         # ruff
make api          # http://127.0.0.1:8000/docs  (Ctrl+C để dừng)
```

`make local` in ra số dòng fact, tổng doanh thu, số KH trong RFM. Thử API:

```bash
curl 'http://127.0.0.1:8000/kpi/daily'
curl 'http://127.0.0.1:8000/top-products?limit=5'
curl 'http://127.0.0.1:8000/rfm'
curl 'http://127.0.0.1:8000/metrics'      # xem semantic layer
```

### Mart & endpoint

| Mart (DuckDB) | Endpoint API | Ý nghĩa |
|---------------|--------------|---------|
| `mart_daily_sales` | `/kpi/daily` | Doanh thu, đơn, AOV theo ngày × cửa hàng × ngành hàng |
| `mart_top_products` | `/top-products` | Xếp hạng sản phẩm theo doanh thu |
| `mart_customer_rfm` | `/rfm` | Phân khúc RFM khách loyalty |
| `mart_basket_size` | `/basket` | Số mặt hàng trung bình / đơn theo cửa hàng |

---

## Stack đầy đủ: ClickHouse + Metabase (cần Docker)

```bash
cp .env.example .env
make up            # clickhouse-server + metabase (+ healthcheck)
make load-ch       # 01_dims.sql + 02_fact_sales.sql
make marts-ch      # 03_marts.sql (AggregatingMergeTree + materialized views)
make config-check  # validate docker-compose
make down          # dừng
```

- ClickHouse: http://localhost:8123 — kho OLAP, chứa star schema + marts.
- Metabase: http://localhost:3000 — BI/dashboard.
- (tuỳ chọn) Adminer: `docker compose --profile tools up` → http://localhost:8080

ClickHouse minh hoạ **pre-aggregation thật**: mart là `AggregatingMergeTree`
lưu *state* (`sumState`, `uniqState`); materialized view cập nhật mart **mỗi khi
insert fact**; truy vấn đọc bằng `sumMerge` / `uniqMerge`.

### 4 dashboard card mẫu (Metabase)

1. **Doanh thu theo ngày** — line chart từ `mart_daily_sales`.
2. **Top 10 sản phẩm** — bar ngang từ `mart_top_products`.
3. **Cơ cấu doanh thu theo ngành hàng** — pie/donut theo `category`.
4. **Phân khúc khách hàng RFM** — table + filter `segment` từ `mart_customer_rfm`.

Chi tiết kết nối + SQL từng card: [`dashboards/metabase_setup.md`](dashboards/metabase_setup.md).

---

## Cấu trúc thư mục

```
demo/
├── README.md
├── docker-compose.yml          # clickhouse + metabase (+ adminer profile)
├── .env.example
├── Makefile                    # up/down/load-ch/marts-ch/local/api/test/lint/clean/all
├── requirements.txt
├── pyproject.toml              # cấu hình ruff + pytest
├── sql/
│   ├── clickhouse/
│   │   ├── 01_dims.sql         # dim_* MergeTree
│   │   ├── 02_fact_sales.sql   # fact partition/order by + view enriched
│   │   └── 03_marts.sql        # AggregatingMergeTree + materialized views
│   └── duckdb/
│       └── build_star.sql      # star schema + marts (bản chạy được)
├── src/serving/
│   ├── config.py               # đường dẫn, hằng số sinh dữ liệu
│   ├── generate_data.py        # sinh sales VN -> csv/parquet
│   ├── build_duckdb.py         # nạp data, dựng star + marts (fallback, target test)
│   ├── query_api.py            # FastAPI phục vụ marts
│   └── semantic.py             # semantic layer: metric = SQL dùng chung
├── dashboards/
│   └── metabase_setup.md
└── tests/
    ├── conftest.py             # fixture nhỏ, KPI tính tay
    ├── test_marts.py           # assert KPI chính xác (revenue, AOV, top, RFM, basket)
    └── test_semantic.py        # metric SQL resolve + đúng giá trị
```

## Vì sao DuckDB là fallback?

DuckDB là OLAP **in-process** (như "SQLite cho phân tích"): không cần server,
một file `.duckdb`, đọc thẳng Parquet/CSV. Nó dựng **đúng** star schema + marts
như ClickHouse nên dùng làm: (1) bản demo chạy ngay không Docker, (2) **target
test** để khẳng định số liệu KPI chính xác — logic mart được kiểm chứng trước
khi mang lên ClickHouse cho quy mô lớn.
