# Buổi 7 — Lakehouse: NhàTốt (proptech VN)

Demo một **Lakehouse** hoàn chỉnh cho dữ liệu tin đăng bất động sản Việt Nam
("NhàTốt"): **object storage (MinIO/S3)** + **open table format (Apache Iceberg)** +
**kiến trúc medallion (bronze → silver → gold)** + **SQL engine (Trino)**.

Trình diễn các năng lực cốt lõi của table format hiện đại:
**schema evolution, partition, time travel / snapshot, và ACID MERGE/upsert**.

---

## 1. Kiến trúc

```
            NGUỒN (raw)                  LAKEHOUSE trên MinIO (S3) + Apache Iceberg
   ┌───────────────────────────┐
   │ listings_YYYY-MM-DD.json   │      ┌──────────────────────────────────────────────┐
   │ agents.csv                 │      │              Iceberg tables                    │
   │ price_history.csv          │      │                                                │
   │ (kèm record BẨN có chủ ý)  │      │   ┌──────────┐   ┌──────────┐   ┌──────────┐   │
   └────────────┬──────────────┘      │   │  BRONZE  │   │  SILVER  │   │   GOLD   │   │
                │                       │   │ raw,     │──▶│ clean,   │──▶│ aggregate│   │
        ingest  │  append (mỗi ngày     │   │ append   │   │ typecast │   │ (BI)     │   │
                │   = 1 snapshot)       │   │ schema-  │   │ dedupe + │   │          │   │
                ▼                       │   │ on-read  │   │ MERGE    │   │ part by  │   │
        ┌───────────────┐               │   │          │   │ upsert,  │   │ —        │   │
        │ bronze.py     │──────────────▶│   │          │   │ part by  │   │          │   │
        │ silver.py     │               │   │          │   │ (tỉnh,   │   │          │   │
        │ gold.py       │               │   │          │   │  tháng)  │   │          │   │
        └───────────────┘               │   └──────────┘   └──────────┘   └──────────┘   │
           (PySpark +                    └──────────────────┬───────────────────────────┘
            Iceberg)                                        │  metadata: Iceberg REST catalog
                                                            │  data + metadata files: MinIO bucket "warehouse"
                                                            ▼
                                                   ┌──────────────────┐
                                                   │   Trino (SQL)    │  time travel, MERGE,
                                                   │  catalog=iceberg │  partition pruning
                                                   └──────────────────┘
```

### Tại sao "Lakehouse"?
- **Data lake** (rẻ, mở: object storage + file Parquet) + **tính năng warehouse**
  (ACID, schema, transaction, time travel) nhờ **table format** đặt lên trên file.
- **Apache Iceberg** lưu *metadata* (danh sách file, snapshot, schema, partition spec)
  tách khỏi *data*. Mỗi lần ghi tạo một **snapshot** mới ⇒ time travel & rollback.

### Các khái niệm trình diễn
| Khái niệm | Thể hiện ở đâu |
|---|---|
| **Table format** | Iceberg table `bronze/silver/gold` trên MinIO; metadata ở Iceberg REST catalog |
| **Partition** | `silver.listings` partition theo `(province, month)` ⇒ Trino prune partition |
| **Schema-on-read tối thiểu** | `bronze.py` append raw, không ép schema chặt |
| **Schema evolution** | thêm cột `month` ở silver; Iceberg cho `ALTER TABLE ... ADD COLUMN` không rewrite |
| **Time travel / snapshot** | mỗi `append`/`MERGE` = 1 snapshot; truy vấn `FOR VERSION AS OF` / `$snapshots` |
| **ACID MERGE / upsert** | `silver.py` MERGE theo `listing_id`: tin xuất hiện nhiều ngày ⇒ giữ bản mới nhất |

---

## 2. Bộ dữ liệu (VN)

`generate_listings.py` sinh nhiều "ngày crawl":
- **listings**: `loại BĐS` (căn hộ / nhà phố / đất nền), `quận/tỉnh`, `diện tích m2`,
  `giá VND`, `số phòng ngủ`, `trạng thái` (còn / đã bán).
- **agents**: môi giới (dimension).
- **price_history**: lịch sử đổi giá theo `listing_id`.
- **Record bẩn có chủ ý**: giá ≤ 0, diện tích = 0, tên quận sai chính tả
  (`"quan 1"`, `"Q.1"`), trạng thái lẫn lộn (`"con"`, `"available"`), và **trùng
  `listing_id` giữa các ngày** ⇒ để tầng silver làm sạch + MERGE upsert.

---

## 3. Chạy thử (đường COMPOSE — đầy đủ Iceberg/MinIO/Trino)

> Cần Docker. Stack: MinIO + mc + Iceberg REST + Spark + Trino.

```bash
cp .env.example .env
make compose-config          # validate docker-compose.yml
make up                      # bật MinIO + iceberg-rest + spark + trino
make init-bucket             # tạo bucket "warehouse" trên MinIO
make generate                # sinh dữ liệu nguồn vào ./data (mount vào container spark)
make bronze && make silver && make gold   # chạy medallion trong container spark (Iceberg thật)
make query                   # vài câu Trino mẫu
```

- MinIO console: <http://localhost:9001> (user/pass theo `.env`)
- Trino UI/CLI: <http://localhost:8080>, catalog `iceberg`.

### Ví dụ truy vấn Trino (time travel + MERGE đã có sẵn)

```sql
-- danh sách snapshot của bảng silver
SELECT snapshot_id, committed_at, operation
FROM iceberg.silver."listings$snapshots"
ORDER BY committed_at;

-- TIME TRAVEL: đọc silver tại snapshot cũ (trước đợt MERGE thứ 2)
SELECT count(*) FROM iceberg.silver.listings FOR VERSION AS OF <snapshot_id>;

-- partition pruning: chỉ quét partition tỉnh HCM, tháng 2026-05
SELECT property_type, count(*) n
FROM iceberg.silver.listings
WHERE province = 'Hồ Chí Minh' AND month = '2026-05'
GROUP BY property_type;

-- gold đọc trực tiếp
SELECT * FROM iceberg.gold.price_per_m2_by_district ORDER BY avg_price_per_m2 DESC LIMIT 10;
```

---

## 4. Chạy nhanh KHÔNG Docker (local fallback)

Toàn bộ **logic medallion** chạy được trên ổ cứng, không cần MinIO/Trino:

```bash
make setup     # pip install -e ".[dev]"   (lần đầu)
make local     # generate -> bronze -> silver -> gold trên ./_warehouse
make local-query
```

`make local` tự chọn engine (`LAKEHOUSE_ENGINE=auto`):
1. **PySpark + Iceberg** (hadoop catalog cục bộ `./_warehouse/iceberg`) nếu máy có
   `pyspark` + Java ⇒ có **time travel / MERGE / partition Iceberg THẬT** offline.
   Ép dùng: `make local-spark`.
2. Không có Spark ⇒ **DuckDB + Parquet** (`./_warehouse/{bronze,silver,gold}`):
   bronze *append-only*, silver *MERGE upsert* theo `listing_id` (qua
   `transforms.merge_upsert`) + partition Hive-style `province=.../month=...`, gold
   aggregates. **Cùng một lõi logic** (`src/lakehouse/transforms.py`) với đường Spark.

### Kiểm thử & lint (không cần Docker)
```bash
make test      # pytest: logic clean/dedupe/MERGE + aggregates + end-to-end DuckEngine
make lint      # ruff
```

---

## 5. Cấu trúc thư mục

```
demo/
  README.md                 docker-compose.yml      Makefile      .env.example  .gitignore
  conf/
    trino/catalog/iceberg.properties
    spark/spark-defaults.conf
  src/lakehouse/
    config.py  generate_listings.py
    transforms.py           # LÕI logic thuần (pandas) — testable, không cần hạ tầng
    engine.py               # SparkEngine (Iceberg) | DuckEngine (Parquet) + get_engine()
    spark_session.py        # builder Iceberg + S3A / hadoop catalog local
    bronze.py  silver.py  gold.py  query.py
  tests/
    conftest.py  test_silver_logic.py  test_gold_logic.py  test_duck_engine.py
```

### Bảng GOLD
| Bảng | Ý nghĩa |
|---|---|
| `gold.price_per_m2_by_district` | giá TB / m² theo (tỉnh, quận) |
| `gold.count_by_property_type` | số tin theo loại BĐS |
| `gold.sold_ratio_by_province` | tỉ lệ đã bán theo tỉnh |
| `gold.price_volatility` | biến động giá theo `listing_id` (từ `price_history`) |

---

## 6. Ghi chú vận hành
- Secrets qua `.env` (mẫu ở `.env.example`); không commit `.env`.
- `make clean` xoá `_warehouse/`, `data/` và cache.
- Bản local DuckDB **mô phỏng** semantics Iceberg để học logic; bản compose mới là
  Iceberg/Trino thật (time travel `$snapshots`, MERGE ACID, partition pruning).
