# ViettelX CDR Batch — Demo Buổi 8 (Spark Batch Part 1)

Pipeline batch xử lý **Call Detail Records (CDR)** của nhà mạng ảo **ViettelX**
bằng **Apache Spark (PySpark)**. Mục tiêu Buổi 8: làm chủ **DataFrame API**, đọc/ghi
**parquet**, **partition**, **groupBy/agg**, **broadcast join**, **cache**,
**repartition vs coalesce**, **spark-submit** và **đọc Spark UI**.

> Joins nâng cao, window functions và tuning sâu là nội dung Part 2 (Buổi 9) — bài này
> giữ ở mức nền tảng.

---

## 1. Kiến trúc job (DAG)

Pipeline theo mô hình *medallion* (bronze → silver → gold):

```
        ┌──────────────────────┐
        │  generate_cdr.py     │  (Python thuần, sinh data lớn deterministic)
        │  ~500k CDR + dim subs│
        └──────────┬───────────┘
                   │ raw CSV (partition theo ngay=YYYY-MM-DD) + subscribers.csv
                   ▼
   ┌───────────────────────────────┐
   │ JOB 1: INGEST (ingest.py)     │
   │  read CSV (schema tường minh) │
   │  -> clean()  [df -> df]       │
   │  -> write parquet partitionBy │
   └───────────────┬───────────────┘
                   │ bronze_cdr/ (parquet, partition theo ngay)
                   ▼
   ┌───────────────────────────────┐        ┌──────────────────┐
   │ JOB 2: ENRICH (enrich.py)     │◄───────│ dim subscribers  │
   │  add_peak_flag() [df -> df]   │ BROAD- │ (gói cước)       │
   │  join_subscribers() broadcast │ CAST   └──────────────────┘
   │  -> write silver parquet      │
   └───────────────┬───────────────┘
                   │ silver_cdr_enriched/  (CACHE khi aggregate)
                   ▼
   ┌─────────────────────────────────────────────┐
   │ JOB 3: AGGREGATE (aggregate.py)             │
   │  cache(silver) — dùng lại cho 4 KPI         │
   │   ├─ revenue_by_province_day                │
   │   ├─ arpu_by_plan                           │
   │   ├─ top_data_towers (DATA)                 │
   │   └─ call_type_distribution                 │
   │  -> write gold/* (coalesce(1)) + summary csv│
   └─────────────────────────────────────────────┘
```

`jobs/main.py` orchestrate cả 3 stage qua `argparse` (`--stage ingest|enrich|aggregate|all`).

---

## 2. Dữ liệu

**CDR** (`data/raw_cdr_csv/ngay=.../part-*.csv`):

| cột | ý nghĩa |
|---|---|
| `caller_msisdn` / `callee_msisdn` | số gọi/nhận (09x, 03x) |
| `start_time` | thời điểm bắt đầu |
| `duration_sec` | thời lượng (VOICE) |
| `call_type` | VOICE / SMS / DATA |
| `cell_tower` / `province` | tháp sóng / tỉnh |
| `bytes_used` | lưu lượng (DATA) |
| `cost_vnd` | cước (VND) |

**Dim subscribers** (`data/subscribers.csv`): `msisdn`, `plan_type` (prepaid/postpaid),
`plan_name`, `activated_date`.

---

## 3. Chạy thử 60 giây (local — không cần cụm)

PySpark cài qua `pip` đã **đóng gói sẵn Spark**, chỉ cần **Java/JRE** trên máy.

```bash
make setup        # tạo venv + cài pyspark, loguru, pytest, ruff
make gen-data     # sinh CDR nhỏ (~50k dòng) -> data/
make run          # ingest -> enrich -> aggregate, in KPI ra console
# hoặc gọn 1 phát:
make all          # setup + gen-data + run + test + lint
```

Kết quả ghi tại `output/`:
- `bronze_cdr/` (parquet, partition `ngay=...`)
- `silver_cdr_enriched/`
- `gold/{revenue_by_province_day,arpu_by_plan,top_data_towers,call_type_distribution}/`
- `summary_csv/` (1 file CSV ARPU theo gói cước, xem nhanh không cần Spark)

Sinh data lớn thật (~500k): `make gen-data-big`.

---

## 4. Chạy trên cụm Spark (docker-compose)

```bash
make run-cluster      # docker compose up --build
```

- `spark-master` + `spark-worker` (bitnami/spark 3.5), thư mục project mount vào `/opt/cdr`.
- Container `cdr-job` sinh data rồi `spark-submit` job lên cụm
  (`--master spark://spark-master:7077`).
- **Spark Master UI:** http://localhost:8080
- **Spark Application UI:** http://localhost:4040 (khi job đang chạy)

Submit thủ công bên trong container:

```bash
spark-submit --master spark://spark-master:7077 \
  --conf spark.sql.shuffle.partitions=8 \
  src/cdr_batch/jobs/main.py --stage all --show
```

---

## 5. Các điểm Spark cần nhớ (Buổi 8)

- **Schema tường minh khi đọc CSV**: tránh `inferSchema` quét thêm 1 pass trên data lớn.
- **partitionBy("ngay")** lúc ghi parquet → cây thư mục `ngay=YYYY-MM-DD` →
  **partition pruning** khi đọc lại (chỉ quét partition cần).
- **Broadcast join**: dim `subscribers` nhỏ → `F.broadcast(subs)` để Spark gửi bản sao
  tới mọi executor, **không shuffle** bảng CDR khổng lồ. (`jobs/enrich.py`)
- **cache()**: bảng silver được dùng lại cho 4 KPI → cache + `.count()` để materialize,
  tránh đọc parquet 4 lần. Nhớ `unpersist()`. (`jobs/aggregate.py`)
- **`spark.sql.shuffle.partitions`**: mặc định 200 — quá lớn cho data nhỏ local →
  set 8 trong `spark_session.py` để khỏi sinh hàng trăm file rỗng.

### repartition vs coalesce

| | `repartition(n)` | `coalesce(n)` |
|---|---|---|
| Shuffle | **Có** (full shuffle) | **Không** (gộp partition sẵn có) |
| Tăng số partition | Được | **Không** (chỉ giảm) |
| Cân bằng dữ liệu | Đều | Có thể lệch |
| Dùng khi | Cần chia lại đều / tăng song song | Gom bớt file output (giảm partition) |

Trong demo, gold table nhỏ → `coalesce(1)` để gom về **1 file parquet** cho gọn
(xem `jobs/aggregate.py`). Trên data gold lớn, nên `repartition` theo cột phân vùng
thay vì `coalesce(1)` để tránh dồn hết vào 1 task.

---

## 6. Đọc Spark UI

Khi job chạy, mở **http://localhost:4040** (local) hoặc qua master UI:

- **Jobs/Stages**: mỗi action (write, count, show) → 1 job; stage chia theo shuffle
  boundary. Quan sát số task = số partition.
- **SQL / DataFrame**: xem **physical plan**. Tìm `BroadcastHashJoin` (đúng kỳ vọng broadcast)
  thay vì `SortMergeJoin`.
- **Storage**: thấy bảng silver đã **cache** (Fraction Cached = 100%).
- **Stages → shuffle read/write**: nếu shuffle lớn bất thường → xem lại join/partition.

---

## 7. Cấu trúc thư mục

```
demo/
├── README.md
├── docker-compose.yml        # cụm Spark master+worker (optional)
├── Dockerfile                # image spark-submit job
├── .env.example
├── pyproject.toml            # pyspark, loguru; dev: pytest, ruff
├── Makefile                  # setup/gen-data/run/run-cluster/test/lint/clean/all
├── src/cdr_batch/
│   ├── config.py             # cấu hình + layout layer
│   ├── spark_session.py      # builder local[*] + tunables
│   ├── generate_cdr.py       # sinh CDR lớn -> raw csv partition + dim subs
│   └── jobs/
│       ├── ingest.py         # raw csv -> bronze parquet (clean df->df)
│       ├── enrich.py         # broadcast join + peak/offpeak
│       ├── aggregate.py      # 4 KPI gold (groupBy/agg, cache)
│       └── main.py           # orchestrator argparse
├── tests/                    # SparkSession local; assert số chính xác
│   ├── conftest.py
│   ├── test_enrich.py
│   └── test_aggregate.py
└── sample/                   # CSV tí hon cố định cho test
    ├── cdr_tiny.csv
    └── subscribers_tiny.csv
```

---

## 8. Test & lint

```bash
make test    # pytest: peak/offpeak, broadcast join, ARPU & revenue (số chính xác)
make lint    # ruff check
```

Transformation được tách thành **hàm thuần `df -> df`** (trong `ingest.py`, `enrich.py`,
`aggregate.py`) nên test assert được trên DataFrame nhỏ với SparkSession local.
