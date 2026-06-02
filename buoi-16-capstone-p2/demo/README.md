# DuLịchViệt — Capstone Part 2 (Buổi 16 / Demo Day)

> **FINALE của khoá "Data Engineer: Zero to Hero".**
> Đây là **Phần 2** của capstone, **tiếp nối Buổi 15** (cùng miền dữ liệu — nền tảng du
> lịch VN kiểu Traveloka). Phần 1 dựng **batch** (bookings/inventory/payments marts).
> Phần 2 bồi thêm: **lớp streaming**, **lớp serving + dashboard**, **điều phối đầu-cuối**,
> **data quality + lineage**, và một **runbook Demo Day** chỉn chu.
>
> Repo **tự chứa (self-contained)** — không phụ thuộc file Buổi 15, mọi thứ cần thiết
> đều được tái tạo tại đây. Chạy **cục bộ, không cần Docker**.

---

## 1. Kiến trúc capstone tổng

```
                          ┌──────────────────────── DuLịchViệt — Capstone P2 ────────────────────────┐
                          │                                                                          │
   NGUỒN (raw CSV)        │   BATCH (DuckDB, medallion)            SERVING (đọc marts + live KPI)     │
 ┌──────────────────┐     │  ┌──────────┐  ┌──────────┐           ┌───────────────────────────────┐  │
 │ bookings.csv     │────────▶│ bronze  │─▶│ silver   │──┬──────▶ │ marts/*.parquet (gold)        │  │
 │ payments.csv     │     │  │ (thô)   │  │ (sạch)   │  │        │   mart_destination            │  │
 │ destinations.csv │     │  └──────────┘  └──────────┘  │        │   mart_daily_revenue          │  │
 │ hotels.csv       │     │                    │         │        │   mart_channel                │  │
 └──────────────────┘     │              ┌─────▼─────┐    │        └───────────────┬───────────────┘  │
                          │              │ DQ GATE   │    │ gold               ┌───▼────────┐         │
                          │              │ (batch)   │    └───────────────────▶│  FastAPI   │         │
                          │              └───────────┘                         │  /kpi ...  │◀── HTML │
   STREAMING (mô phỏng)   │                                                    │  /live ... │  dashbd │
 ┌──────────────────┐     │  ┌──────────┐  ┌────────────┐  ┌───────────┐       └────────────┘         │
 │ producer.py      │────────▶│ events  │─▶│ processor  │─▶│ DQ GATE   │── live KPI snapshot ─────────┘
 │ (booking+click)  │     │  │ (queue) │  │ (tumbling) │  │ (stream)  │   (live_kpi.json + parquet)  │
 └──────────────────┘     │  └──────────┘  └────────────┘  └───────────┘                              │
                          │                                                                          │
   ĐIỀU PHỐI (orchestration/runner.py): toposort DAG, retries, GATE halt                              │
   gen → bronze → silver → dq_batch → gold → dq_gold → stream → publish_serving                       │
                          │                                                                          │
   LINEAGE (lineage.py): nodes/edges → data/lineage.json (+ ASCII)                                    │
                          └──────────────────────────────────────────────────────────────────────────┘
```

- **Batch**: bronze (nạp thô) → silver (làm sạch, join điểm đến) → gold (3 marts) → export parquet.
- **Streaming**: `producer` phát `BookingEvent`/`ClickEvent` → `processor` (tumbling window
  60s, **pure**) tính *đặt phòng/phút*, *doanh thu live*, *điểm đến hot*.
- **Serving**: FastAPI đọc marts parquet + live KPI snapshot; dashboard HTML tĩnh gọi API.
- **Orchestration**: runner tự viết, có **DQ gate** chặn pipeline khi dữ liệu xấu.
- **DQ + Lineage**: cổng chất lượng (batch + stream) và đồ thị lineage xuất `lineage.json`.

---

## 2. Cách chạy (cục bộ — nguồn chân lý)

Yêu cầu: Python ≥ 3.11.

```bash
make setup      # cài gói (editable + dev)
make demo       # gen → batch → DQ → stream snapshot → publish; in hướng dẫn mở dashboard
make serve      # bật FastAPI ở http://127.0.0.1:8000
# mở trình duyệt: http://127.0.0.1:8000/        (dashboard)
#                 http://127.0.0.1:8000/kpi/overview   (JSON)

make test       # pytest (batch/stream/DQ/orchestrator/API)
make lint       # ruff
make all        # setup + run-all + test + lint  (xanh, KHÔNG cần Docker)
make clean      # xoá data/ + cache
```

Lệnh lẻ qua CLI: `python -m dulichviet.cli {gen|batch|stream|run-all|serve|demo}`.

### Đường nâng cao (tuỳ chọn, KHÔNG bắt buộc)

`docker-compose.yml` phác hoạ stack "thật": **Kafka → Flink → ClickHouse → API**. Trong demo,
ba lớp đầu được thay bằng `producer.py` / `processor.py` / DuckDB marts. Kiểm tra cú pháp:

```bash
docker compose config
```

---

## 3. DEMO DAY RUNBOOK (kịch bản trình diễn)

> Mỗi bước ~1–2 phút. Tổng ~12–15 phút. Trình bày bằng tiếng Việt.

1. **Mở màn (30s).** "DuLịchViệt — nền tảng đặt phòng du lịch VN. Hôm nay trình diễn một
   data platform đầu-cuối: batch + streaming + serving, có data quality và lineage."
2. **Sinh nguồn.** Chạy `make gen`. Giải thích 4 bảng nguồn; nhấn mạnh có **bản ghi bẩn cố ý**
   (amount âm, nights = 0) để lát nữa DQ bắt.
3. **Batch medallion.** Chạy `make batch`. Nói về **bronze → silver → gold**: silver lọc dữ liệu
   bẩn + chỉ giữ `confirmed`; gold tạo 3 marts; export ra parquet.
4. **Data Quality gate.** Mở `quality/checks.py`. Nêu 5 check batch (đủ booking, không null khoá,
   doanh thu tối thiểu, không lọt bản ghi bẩn, gold khớp silver). "Nếu fail → pipeline **HALT**."
5. **Streaming live.** Chạy `make stream`. Chỉ vào bảng **rich** real-time: *đặt phòng/phút*,
   *doanh thu live*, *điểm đến hot* (Hạ Long, Hội An, Đà Lạt, Phú Quốc…). Đây là `processor.py`
   thuần — tumbling window 60s.
6. **Điều phối đầu-cuối.** Chạy `make run-all`. Chỉ ra **thứ tự DAG** in ra:
   `gen → bronze → silver → dq_batch → gold → dq_gold → stream → publish_serving`,
   có **retries** và **gate halt**.
7. **Lineage.** Mở `data/lineage.json` (hoặc `python -m dulichviet.lineage`). "Mỗi dataset/process
   là một node; cạnh là luồng dữ liệu — truy vết được nguồn gốc mọi con số."
8. **Serving + Dashboard.** Chạy `make serve`, mở `http://127.0.0.1:8000/`. Lướt các thẻ KPI,
   bảng top điểm đến, doanh thu theo ngày, điểm đến hot (live). Mở thêm `/kpi/overview` (JSON).
9. **Chốt.** "Toàn bộ chạy cục bộ, kiểm thử tự động xanh (`make test`), và có thể nâng cấp lên
   Kafka/Flink/ClickHouse qua `docker-compose.yml` mà không đổi mô hình."

---

## 4. Bản đồ tới toàn bộ 16 buổi

| Buổi | Chủ đề | Hiện diện trong capstone |
|-----:|--------|--------------------------|
| 1 | Linux / Shell | `Makefile`, CLI, cấu trúc thư mục dữ liệu |
| 2 | Python cho DE | toàn bộ codebase `src/dulichviet/` |
| 3 | Cấu trúc dữ liệu / giải thuật | `dag.toposort`, aggregator cửa sổ |
| 4 | SQL nền tảng | bronze/silver/gold trên DuckDB |
| 5 | SQL nâng cao | marts gold (GROUP BY, ranking, join) |
| 6 | Mô hình hoá dữ liệu | medallion bronze/silver/gold, marts |
| 7 | Data warehouse | DuckDB warehouse + marts parquet |
| 8 | ETL/ELT | `batch/pipeline.py` (E-L-T) |
| 9 | File format & storage | parquet export, đọc parquet ở serving |
| 10 | Batch processing | `batch/` toàn bộ |
| 11 | Orchestration | `orchestration/dag.py` + `runner.py` |
| 12 | Data quality / testing | `quality/checks.py`, bộ `tests/` |
| 13 | Streaming | `streaming/` (events/producer/processor/run_stream) |
| 14 | Serving / API / BI | `serving/api.py` + `dashboard.html` |
| 15 | **Capstone P1 (batch)** | nền batch được tái tạo & mở rộng tại đây |
| 16 | **Capstone P2 (Demo Day)** | **chính repo này** — tích hợp tất cả + lineage + runbook |

---

## 5. Cây thư mục

```
demo/
├── README.md                  # tài liệu + runbook (file này)
├── Makefile                   # setup/gen/batch/stream/serve/run-all/test/lint/clean/all/demo
├── pyproject.toml             # deps + cấu hình ruff/pytest
├── docker-compose.yml         # stack nâng cao (Kafka/Flink/ClickHouse) — tuỳ chọn
├── .gitignore
├── src/dulichviet/
│   ├── config.py              # đường dẫn + hằng số nghiệp vụ
│   ├── batch/                 # generate_sources.py + pipeline.py (bronze/silver/gold)
│   ├── streaming/             # events / producer / processor (pure) / run_stream
│   ├── quality/checks.py      # DQ gate batch + stream
│   ├── lineage.py             # nodes/edges → lineage.json + ASCII
│   ├── orchestration/         # dag.py (toposort) + runner.py (retries, gate halt)
│   ├── serving/               # api.py (FastAPI) + dashboard.html
│   └── cli.py                 # typer CLI
└── tests/                     # test_silver_gold / processor / quality / runner / api
```
