# DuLịchViệt — Capstone Phần 1 (Buổi 15)

> Nền tảng dữ liệu cho một aggregator du lịch VN kiểu Traveloka: ingest **đa nguồn /
> đa định dạng** → kiến trúc **medallion** (bronze → silver → gold) trên **DuckDB +
> parquet**, có **Data Quality gate** và một **orchestrator (DAG runner) tự viết**.
> Chạy **end-to-end ngay trên máy, không cần Docker**.

Đây là **nền móng** của capstone. Buổi 16 (Phần 2) sẽ gắn thêm streaming + serving +
demo trực quan lên trên chính nền này.

---

## 1. Kiến trúc tổng thể

```
                         NGUỒN (đa định dạng, có bản ghi BẨN)
   ┌───────────┬───────────┬───────────┬───────────┬───────────┬───────────────┐
   │bookings   │inventory  │customers  │reviews    │payments   │partner_feed   │
   │  .csv     │  .json    │  .csv     │  .jsonl   │  .csv     │  .json (lồng) │
   └─────┬─────┴─────┬─────┴─────┬─────┴─────┬─────┴─────┬─────┴───────┬───────┘
         │           │           │           │           │             │
         ▼           ▼           ▼           ▼           ▼             ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │ EXTRACTORS  (đọc CSV/JSON/JSONL/feed lồng nhau) ─────────────────────────  │
   └───────────────────────────────────┬──────────────────────────────────────┘
                                        ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │ BRONZE   land as-is + metadata (_source/_ingested_at/_run_date)  → parquet │
   └───────────────────────────────────┬──────────────────────────────────────┘
                                        ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │ SILVER   clean · typecast · DEDUPE · chuẩn hoá điểm đến + VND · SCD       │
   │          inventory ; tách BẢN GHI BẨN ──────────────► QUARANTINE (parquet)│
   └───────────────────────────────────┬──────────────────────────────────────┘
                                        ▼
                             ┌────────────────────┐   FAIL (lỗi cứng)
                             │   DQ GATE           │ ───────────────► CHẶN gold
                             │ schema·range·ref·   │                  (downstream
                             │ freshness·not_null  │                   = skipped)
                             └─────────┬──────────┘
                                  PASS │
                                       ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │ GOLD (DuckDB SQL trên silver parquet) → marts parquet                     │
   │  gmv_by_destination_month · occupancy_by_item · aov · review_sentiment    │
   │  · top_tours · customer_cohort                                             │
   └──────────────────────────────────────────────────────────────────────────┘

   Tất cả các bước trên do ORCHESTRATOR tự viết điều phối:
   ┌──────────────────────────────────────────────────────────────────────────┐
   │ DAG (Task + deps)  →  topological sort  →  chạy tuần tự                   │
   │   • retry mỗi task   • DQ gate fail = chặn downstream   • run_report.json │
   └──────────────────────────────────────────────────────────────────────────┘

         gen_sources ──► bronze ──► silver ──► dq_gate ──►(PASS) gold
```

Lakehouse ở đây = **parquet làm storage** + **DuckDB làm engine truy vấn** (mart SQL).

---

## 2. Chạy toàn bộ pipeline trong ~2 phút

```bash
cd buoi-15-capstone-p1/demo

make all        # setup venv + sinh nguồn + chạy pipeline + test + lint  (XANH)
```

Hoặc từng phần:

```bash
make setup        # tạo .venv (ưu tiên uv) + cài deps
make gen-sources  # sinh 6 nguồn thô (có bản ghi bẩn) vào data/raw/
make run          # chạy pipeline qua orchestrator → in run report
make test         # pytest (silver/gold/quality/runner)
make lint         # ruff
make clean        # xoá data/ + cache
```

Khám phá nhanh sau khi chạy:

```bash
.venv/bin/dulichviet status                 # run report + AOV
.venv/bin/dulichviet step silver --verbose  # chạy lẻ một bước để gỡ lỗi
```

Sản phẩm tạo ra:

```
data/raw/         # nguồn thô
data/bronze/      # *.parquet as-is + metadata
data/silver/      # *.parquet đã làm sạch
data/quarantine/  # *_bad.parquet — bản ghi bẩn + lý do
data/gold/        # *.parquet marts KPI
data/reports/run_report.json   # nhật ký các bước + metrics
data/warehouse.duckdb          # kho DuckDB (view silver + bảng gold)
```

---

## 3. Bản đồ về các buổi trước (Buổi 1–14)

| Thành phần trong demo | Buổi liên quan | Vai trò |
|---|---|---|
| `Makefile`, shell, cấu trúc repo | **B1** Linux/Shell | tự động hoá vận hành, layout dự án |
| `src/` package, `config.py`, typing | **B2–3** Python nền tảng | code sạch, cấu hình tập trung |
| `sources/extractors.py` (CSV/JSON/JSONL) | **B4** đọc/ghi dữ liệu, định dạng | ingest đa định dạng |
| `pydantic`/validation, `quality/checks.py` | **B5** mô hình hoá & kiểm chứng | schema & ràng buộc |
| `transforms/*` bằng pandas | **B6–7** pandas, xử lý batch | clean/transform/aggregate |
| `sql/*.sql` + `warehouse.py` (DuckDB) | **B8–9** SQL & kho dữ liệu | mart hoá bằng SQL trên engine |
| Medallion bronze/silver/gold + parquet | **B10** data lake / lakehouse | phân tầng dữ liệu |
| `quality/` DQ rules + quarantine | **B11** data quality | tin cậy dữ liệu, gate |
| `orchestration/` DAG + runner + retry | **B12** orchestration (Airflow-ish) | điều phối phụ thuộc, retry, report |
| KPI gold (GMV/AOV/occupancy/cohort) | **B13** analytics engineering | mô hình hoá chỉ số kinh doanh |
| `tests/` + `ruff` + CI mindset | **B14** testing & chất lượng code | đảm bảo đúng đắn, có thể tái lập |

---

## 4. Vì sao đây là phần "khó/tích hợp nhất" cho tới giờ

- Gom **6 nguồn / 4 định dạng** với **bản ghi bẩn cố ý** → buộc phải có quarantine.
- **Medallion thật**: bronze giữ nguyên, silver typecast/dedupe/chuẩn hoá + SCD-ish
  cho inventory, gold là mart KPI.
- **DQ gate thật**: rule cứng fail → **chặn** toàn bộ downstream (đã test).
- **Orchestrator tự viết**: DAG + topological sort + retry + run report — không mượn
  Airflow, để hiểu rõ cơ chế.
- Dữ liệu **tái lập được** (deterministic) nên test KPI assert **con số chính xác**
  (vd GMV tổng = 38.5 triệu, AOV = 4.812.500 ₫).

---

## 5. Phần 2 sẽ thêm gì (Buổi 16)

- **Streaming ingestion**: feed đối tác/booking dạng near-real-time (vd Kafka-ish /
  file-arrival), micro-batch nối vào bronze.
- **Serving layer**: API/truy vấn gold (DuckDB → REST/SQL endpoint) + caching.
- **Demo trực quan**: dashboard KPI (điểm đến, occupancy, cohort) trên dữ liệu gold.
- **Incremental & CDC**: chỉ xử lý phần thay đổi thay vì full-refresh.
- **Observability**: nâng run_report thành metrics + cảnh báo khi DQ/freshness suy giảm.

> Nền móng (multi-source → medallion → DQ → orchestration) ở Phần 1 được thiết kế để
> Phần 2 chỉ việc **gắn thêm**, không phải viết lại.

---

## 6. Stack tuỳ chọn (Docker)

Đường chạy chuẩn là **local trên máy** (mục 2). `docker-compose.yml` chỉ là phiên bản
"giàu" tuỳ chọn để đóng gói pipeline trong container — không bắt buộc cho capstone.
```bash
docker compose up --build   # tuỳ chọn
```
