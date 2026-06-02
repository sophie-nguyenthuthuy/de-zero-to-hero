# Buổi 9 — Spark Batch P2 (NÂNG CAO): Credit-Risk Feature Pipeline · NgânHàngSố

Demo **production-grade**, chạy được với **PySpark LOCAL** (pip đã bundle Spark,
chỉ cần 1 JRE). Đây là "người anh khó hơn" của Buổi 8: tập trung vào **kỹ thuật
Spark nâng cao** — joins phức tạp (broadcast vs shuffle, xử lý **skew bằng salting**),
**window functions**, **UDF vs pandas_udf**, **partitioning/bucketing**, **cache**,
**AQE**, **performance tuning** và **đọc physical plan** qua `explain()`.

Bài toán: xây **feature pipeline rủi ro tín dụng** cho ngân hàng số VN và chấm
**điểm rủi ro theo luật (rule-based)** -> band `LOW/MEDIUM/HIGH`.

---

## 1. Kiến trúc pipeline (ASCII)

```
            sinh dữ liệu (deterministic, có SKEW theo vài khách VIP)
            ┌───────────────────────────────────────────────────────┐
            │  customers  accounts  transactions  loans  bureau      │  (parquet, bronze/silver)
            └───────────────────────────────────────────────────────┘
                                   │
        ┌──────────────────────────┼─────────────────────────────┐
        ▼                          ▼                              ▼
  transaction_features      loan_features                   credit_bureau
  (WINDOW functions)        (repayment, DPD bucket,         (điểm CIC 300..850)
  rolling 30/90d spend,     utilization, has_default)
  count, running total      └── gộp lên grain customer ─┐
  └── snapshot/agg lên          ┌───────────────────────┘
      grain ACCOUNT  ───────────┤
                                ▼
                    ┌──────────────────────────────────────────┐
                    │            join_pipeline                  │
                    │  • SALTING vế lớn (skew theo account_id)  │
                    │  • BROADCAST dim nhỏ (bureau, loan-agg)   │
                    │  • cuộn lên grain CUSTOMER                │
                    └──────────────────────────────────────────┘
                                ▼
                    udfs.py  → income_risk (pandas_udf, vectorized)
                                ▼
                    risk_score.py → risk_score (0..1) + risk_band
                                ▼
            ┌─────────────────────────────────────────────────────┐
            │  GOLD:  feature_table (parquet)                      │
            │         risk_scores (BUCKETED theo customer_id)      │
            └─────────────────────────────────────────────────────┘
```

---

## 2. Các kỹ thuật nâng cao (giải thích)

### 2.1 Joins: broadcast vs shuffle
- **Shuffle (sort-merge) join**: cả 2 vế bị shuffle theo key qua mạng. Mặc định
  khi cả hai bảng lớn.
- **Broadcast join**: nếu 1 vế đủ NHỎ (< `autoBroadcastJoinThreshold`, mặc định
  10MB), Spark gửi nguyên vế nhỏ tới mọi executor -> **không shuffle vế lớn**.
  Trong code: `join_pipeline.join_account_to_customer` và các dim
  (`bureau`, `loan-agg`) dùng `broadcast(df)` tường minh.

### 2.2 Data skew & SALTING
- Vài khách **VIP** (hot key) chiếm ~70% transactions -> khi join theo
  `account_id`, một vài partition phình to, sinh **straggler** (1 task chạy mãi).
- **Salting** (`join_pipeline.salted_join`):
  1. Vế LỚN: thêm cột `_salt = rand()*S` (rải hot key ra S bucket).
  2. Vế NHỎ: nhân bản thành S bản, mỗi bản 1 `_salt` (qua `crossJoin` với `range(S)`).
  3. Join theo `(key, _salt)` -> hot key bị tách thành S partition con, tải đều hơn.
- **Bất biến**: salted_join cho **kết quả y hệt** naive join (test trong
  `tests/test_join_pipeline.py`). AQE `skewJoin` cũng tự xử skew, nhưng salting
  là cách thủ công cần hiểu rõ.

### 2.3 Window functions
- `Window.partitionBy("account_id").orderBy("txn_day")`.
- `rangeBetween(-(N-1), 0)`: cửa sổ **theo GIÁ TRỊ** cột order (ngày) -> rolling
  N ngày (spend/count 30/90 ngày).
- `rowsBetween(unboundedPreceding, currentRow)`: **running total** (luỹ kế theo dòng).
- Khác biệt: `rangeBetween` dựa trên *giá trị*, `rowsBetween` dựa trên *số dòng*.

### 2.4 UDF vs pandas_udf
- **UDF Python** (`udf`): xử lý từng dòng, serialize Python↔JVM mỗi row -> **chậm**.
- **pandas_udf** (Arrow, vectorized): gửi cả batch (`pandas.Series`) qua Arrow,
  tính vector hoá -> **nhanh hơn nhiều**.
- Quy tắc: ưu tiên hàm built-in Spark SQL > pandas_udf > UDF Python thuần.
  Cả hai trong `udfs.py` cho **cùng kết quả** (cùng ngưỡng thu nhập).

### 2.5 Partitioning / Bucketing
- `risk_scores` ghi bằng **bucketBy(8, "customer_id").sortBy(...)** -> dữ liệu được
  **pre-shuffle on disk** theo `customer_id`. Lần sau join theo `customer_id`
  **không cần shuffle lại** (bucket join).

### 2.6 Cache
- `account_features.cache()` vì bảng này dùng lại nhiều lần (join + count +
  có thể explain). Tránh tính lại window từ đầu. Nhớ `unpersist()` khi xong.

### 2.7 AQE (Adaptive Query Execution)
Bật trong `spark_session.py`:
- `spark.sql.adaptive.enabled=true`
- `coalescePartitions` (gộp partition rỗng sau shuffle)
- `skewJoin.enabled` (tự tách partition lệch)
AQE tối ưu **lúc runtime** dựa trên thống kê thật, bù cho ước lượng tĩnh sai.

---

## 3. Chạy thử (LOCAL)

```bash
cd buoi-09-spark-batch-p2/demo
cp .env.example .env          # chỉnh NUM_* nếu muốn data to/nhỏ hơn

make setup        # tạo .venv + cài pyspark, pandas, ...
make gen-data     # sinh parquet (mặc định 2000 KH, 200k giao dịch, 5 VIP -> SKEW)
make run          # pipeline -> gold + in mẫu risk_scores + DUMP physical plan
make test         # unit test (window/risk/salting đúng chính xác)
make lint         # ruff
```

Hoặc gọn:

```bash
make all          # setup -> gen-data -> run -> test -> lint
```

### Chạy trên CLUSTER (tuỳ chọn)
```bash
docker compose up -d          # spark master + worker
make run-cluster              # SPARK_MASTER=spark://localhost:7077
# Spark master UI: http://localhost:8080
docker compose down
```

---

## 4. Đọc `explain()` / physical plan

`make explain` (hoặc `make run`) in **executedPlan** của big join. Đọc từ
**dưới lên** (lá -> gốc). Các "từ khoá" cần nhìn:

| Toán tử trong plan            | Ý nghĩa |
|-------------------------------|---------|
| `Scan parquet` / `FileScan`   | đọc dữ liệu nguồn (chú ý `PushedFilters`, số cột đọc) |
| `Exchange hashpartitioning`   | **SHUFFLE** — tốn network; muốn ít cái này |
| `BroadcastExchange`           | đang **broadcast** vế nhỏ (tốt cho dim nhỏ) |
| `BroadcastHashJoin`           | join kiểu broadcast (không shuffle vế lớn) |
| `SortMergeJoin`               | join kiểu shuffle (cả 2 vế shuffle + sort) |
| `AdaptiveSparkPlan ... final` | AQE đã chạy & chốt plan lúc runtime |
| `AQEShuffleRead coalesced`    | AQE gộp partition rỗng |
| `HashAggregate`               | bước groupBy/agg |

**Mẹo tune từ plan**:
- Thấy `SortMergeJoin` với 1 vế nhỏ -> ép `broadcast()` để đổi thành
  `BroadcastHashJoin`.
- Thấy `Exchange` thừa thãi -> giảm số shuffle (bucketing, hoặc join lại theo key
  đã partition).
- 1 task chạy lâu bất thường -> nghi **skew** -> salting hoặc bật AQE skewJoin.

---

## 5. Tuning checklist

- [ ] **`spark.sql.shuffle.partitions`**: hạ xuống khi data nhỏ/local (mặc định 200
      quá lớn -> nhiều task rỗng). Đặt qua `SHUFFLE_PARTITIONS` trong `.env`.
- [ ] **Bật AQE** (`adaptive.enabled`, `coalescePartitions`, `skewJoin`).
- [ ] **Broadcast dim nhỏ** thay vì sort-merge; canh `autoBroadcastJoinThreshold`.
- [ ] **Xử lý skew**: salting hot key (hoặc dựa AQE skewJoin).
- [ ] **Cache** bảng dùng lại nhiều lần; nhớ `unpersist()`.
- [ ] **Bucketing** bảng gold theo key hay join để tránh shuffle về sau.
- [ ] **pandas_udf** thay UDF Python; tốt nhất là dùng built-in Spark SQL.
- [ ] **Column pruning / predicate pushdown**: chỉ `select` cột cần; lọc sớm.
- [ ] **Tránh `collect()` trên data lớn**; chỉ collect khi đã thu nhỏ.
- [ ] Đọc `explain()` để xác nhận join/shuffle đúng như mong đợi.

---

## 6. Cấu trúc thư mục

```
demo/
├── README.md
├── docker-compose.yml          # spark cluster (optional)
├── .env.example
├── pyproject.toml
├── Makefile
├── src/credit_risk/
│   ├── config.py               # config từ .env
│   ├── spark_session.py        # builder + AQE + shuffle partitions
│   ├── generate_data.py        # sinh 5 bảng (transactions CÓ SKEW)
│   ├── run_generate.py         # entry: make gen-data
│   ├── run_explain.py          # entry: make explain
│   ├── main.py                 # orchestrate + explain() + bucketing
│   └── features/
│       ├── transaction_features.py  # WINDOW: rolling 30/90d, running total
│       ├── loan_features.py         # repayment ratio, DPD bucket, utilization
│       ├── join_pipeline.py         # broadcast + SALTING skew
│       ├── udfs.py                  # UDF vs pandas_udf
│       └── risk_score.py            # rule-based PD-ish + band
├── tests/                      # window/risk/salting — assert chính xác
└── sample/                     # fixtures tí hon (CSV)
```

> Lưu ý sư phạm: code chú thích bằng **tiếng Việt**, định danh bằng **tiếng Anh**.
> Mọi transform là **thuần (df->df)** nên unit-test khẳng định được chính xác.
