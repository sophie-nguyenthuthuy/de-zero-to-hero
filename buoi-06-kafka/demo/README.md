# Buổi 6 — Kafka + Change Data Capture (CDC) · Demo XeÔm

Demo production-grade về **Change Data Capture**: mọi thay đổi trong Postgres
(bảng `trips` của ứng dụng gọi xe **XeÔm**) được Debezium bắt qua *logical
decoding*, đẩy lên **Kafka**, rồi một **consumer Python** dựng *materialized
view* `trip_summary` và tính **doanh thu hoàn thành theo quận**.

> Triết lý CDC: ứng dụng **chỉ ghi vào DB như bình thường**. Không ai phải
> "double-write" sang Kafka. Debezium đọc WAL (Write-Ahead Log) của Postgres
> nên không bỏ sót và không làm chậm transaction gốc.

---

## 1. Kiến trúc

```
   ┌─────────────┐   INSERT/UPDATE/DELETE    ┌──────────────────────┐
   │ producer.py │ ────────────────────────► │  Postgres (source)   │
   │ (app XeÔm)  │                            │  wal_level = logical │
   └─────────────┘                            │  REPLICA IDENTITY    │
                                              │  FULL + PUBLICATION  │
                                              └──────────┬───────────┘
                                                         │ logical decoding (pgoutput)
                                                         │ đọc WAL
                                                         ▼
                                              ┌──────────────────────┐
                                              │  Debezium connector   │
                                              │  (Kafka Connect)      │
                                              └──────────┬───────────┘
                                                         │ envelope JSON {op,before,after}
                                                         ▼
                  partition theo key = trip_id  ┌──────────────────────┐
                  ┌───────────────────────────► │  Kafka topic          │
                  │                              │  xeom.public.trips    │
                  │                              │  (N partitions)       │
                  │                              └──────────┬───────────┘
                  │                                         │ consumer group "trip-materializer"
                  │   lỗi parse → DLQ                       ▼
   ┌──────────────┴───────┐                      ┌──────────────────────┐
   │ xeom.dlq.trips (DLQ) │ ◄─────────────────── │     consumer.py       │
   └──────────────────────┘                      │  parse envelope       │
                                                 │  apply op c/u/d       │
                                                 └──────────┬───────────┘
                                                            ▼
                                              ┌──────────────────────┐
                                              │  sink.py              │
                                              │  trip_summary +       │
                                              │  revenue_by_quan      │
                                              │  (Postgres / Parquet) │
                                              └──────────────────────┘
```

Thành phần trong `docker-compose.yml`:

| Service | Vai trò | Cổng |
|---|---|---|
| `postgres` | DB nguồn, `wal_level=logical` | 5432 |
| `kafka` | Broker Kafka chạy **KRaft** (không Zookeeper) | 9092 |
| `schema-registry` | Quản lý schema (Confluent) | 8081 |
| `connect` | Kafka Connect + **Debezium 2.7** | 8083 |
| `kafka-ui` | UI xem topic/message (provectus) | 8080 |

---

## 2. Logical replication hoạt động thế nào?

1. Postgres bật `wal_level=logical` → WAL ghi đủ thông tin để *giải mã logic*
   (chứ không chỉ vật lý theo block).
2. `REPLICA IDENTITY FULL` trên `trips` → khi UPDATE/DELETE, WAL chứa **toàn bộ
   dòng cũ** (`before`), nhờ vậy consumer thấy được "trạng thái trước".
3. `CREATE PUBLICATION dbz_xeom_pub FOR TABLE trips, ...` → khai báo bảng nào
   được phát.
4. Debezium tạo một **replication slot** (`dbz_xeom_slot`), dùng plugin
   `pgoutput` (có sẵn trong Postgres) để stream thay đổi → sinh **envelope**:

```json
{ "payload": {
    "before": { ... } | null,
    "after":  { ... } | null,
    "op": "c" | "u" | "d" | "r",
    "source": { "table": "trips", "lsn": 123 },
    "ts_ms": 1717300000000
} }
```

`op`: `c`=insert, `u`=update, `d`=delete, `r`=snapshot ban đầu.

---

## 3. Topic, partition & key

- Topic Debezium mặc định: `<topic.prefix>.<schema>.<table>` → **`xeom.public.trips`**.
- **Message key = primary key** của bảng (`trip_id`). Hệ quả quan trọng:
  - Mọi event của **cùng một trip** rơi vào **cùng một partition** → giữ
    **thứ tự** CREATED → ACCEPTED → ONGOING → COMPLETED cho từng chuyến.
  - Tăng số partition để **scale ngang** consumer mà vẫn đúng thứ tự *trong*
    mỗi trip.
- **Tombstone**: khi DELETE, Debezium phát thêm một message `value=null` cùng
  key → báo cho log-compaction xoá key đó. `consumer.py` xử lý tombstone an toàn.

### CDC op ↦ materialized view

| `op` | Ý nghĩa | Tác động lên view |
|---|---|---|
| `c` / `r` | insert / snapshot | tạo `TripState` mới (status từ `after`) |
| `u` | update | cập nhật status; khi → `COMPLETED` thì **cộng `fare_vnd` vào `revenue_by_quan[pickup_quan]`** (đúng 1 lần) |
| `d` | delete (+ tombstone) | đánh dấu `deleted`, gỡ khỏi `trip_summary` |

> **Exactly-once-ish**: consumer tắt auto-commit (`enable.auto.commit=false`)
> và **commit thủ công** sau khi xử lý → *at-least-once*. Để tránh cộng doanh
> thu trùng khi message lặp lại, `TripMaterializer` ghi nhận mỗi `trip_id` đã
> COMPLETED **đúng một lần** (idempotent) — đây là pattern "effectively-once"
> phía sink.

---

## 4. Consumer group

Consumer dùng `group.id = trip-materializer`. Chạy nhiều instance cùng group →
Kafka tự **chia partition** cho từng instance (rebalance). Muốn một pipeline
độc lập (vd team báo cáo) → đặt `group.id` khác để đọc lại từ đầu mà không
giành offset với pipeline hiện có.

---

## 5. Chạy thử (full path)

> Cần Docker. Phần unit test (mục 6) **không cần** Docker.

```bash
cp .env.example .env

# 1) Khởi động hạ tầng
make up
make status            # đợi tất cả "healthy"

# 2) Đăng ký Debezium connector (idempotent — chạy lại không lỗi)
make register

# 3) Xem topic đã sinh
make topics            # thấy: xeom.public.trips, xeom.public.drivers, ...

# 4) (terminal A) chạy consumer materialize
make consume

# 5) (terminal B) mô phỏng app tạo & chuyển trạng thái chuyến đi
make produce
```

Quan sát: mỗi lần `produce` ghi một `trips` mới rồi UPDATE sang COMPLETED →
trong terminal consumer thấy `revenue_by_quan` tăng dần; mở **kafka-ui**
tại http://localhost:8080 để xem từng message trên `xeom.public.trips`.

**Demo flow tối giản** (insert trip → thấy event):

```bash
docker compose exec postgres psql -U xeom -d xeom -c \
 "INSERT INTO trips (trip_id, driver_id, rider_id, status, pickup_quan, dropoff_quan, fare_vnd, distance_km)
  VALUES (9999, 1, 2, 'CREATED', 'Quận 1', 'Quận 7', 60000, 9.0);
  UPDATE trips SET status='COMPLETED' WHERE trip_id=9999;"
# -> consumer in ra revenue_by_quan["Quận 1"] += 60000
```

---

## 6. Test & lint (KHÔNG cần cluster)

Toàn bộ logic parse envelope + gom doanh thu là **thuần** (không phụ thuộc
Kafka), nên test chạy offline:

```bash
make test     # pytest: parse fixtures Debezium + khẳng định số doanh thu
make lint     # ruff check + format --check
```

`tests/fixtures/` chứa các message Debezium thật (op `c`, `u`→COMPLETED, `d`,
bản unwrap). `test_consumer_logic.py` khẳng định **con số cụ thể** (vd Quận 1 =
55.000đ, Quận 3 = 70.000đ) và xác nhận message hỏng rơi vào **dead-letter**.

---

## 7. Cấu trúc thư mục

```
demo/
├── README.md
├── docker-compose.yml          # postgres(logical)+kafka(KRaft)+SR+connect+ui
├── Makefile                    # up/down/register/topics/produce/consume/test/lint
├── .env.example
├── connectors/
│   ├── pg-source-debezium.json # config Debezium PG connector
│   └── register.sh             # POST/PUT connector (idempotent + wait-for-ready)
├── sql/
│   ├── 01_schema.sql           # bảng + REPLICA IDENTITY FULL + PUBLICATION
│   └── 02_seed.sql             # tài xế / hành khách VN
├── src/cdc/
│   ├── config.py               # cấu hình từ env
│   ├── models.py               # parse Debezium envelope -> TripEvent (pure)
│   ├── producer.py             # mô phỏng app: ghi trips vào Postgres
│   ├── consumer.py             # materialize view (pure) + vòng lặp Kafka
│   └── sink.py                 # ghi aggregate ra Postgres / Parquet
├── pyproject.toml
└── tests/
    ├── test_envelope.py
    ├── test_consumer_logic.py
    └── fixtures/*.json
```
