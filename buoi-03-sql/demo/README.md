# Buổi 3 — PostgreSQL 16: Phòng Khám An Tâm

Demo **production-grade** cho Buổi 3 khoá *Data Engineer: Zero to Hero*.
Chủ đề: thiết kế schema (DDL + CHECK/FK/UUID/extensions/generated columns),
chiến lược index (composite + partial + GIN trgm), SQL nâng cao
(JOIN, window function, CTE, cohort, `DATE_TRUNC`, `LAG`/`RANK`/running total),
phân tích hiệu năng bằng `EXPLAIN ANALYZE`, và cầu nối Python ↔ PostgreSQL
qua SQLAlchemy 2.x.

> Bối cảnh: chuỗi phòng khám VN "An Tâm" với 6 chi nhánh, bác sĩ theo chuyên khoa,
> bệnh nhân (BHYT), lịch khám, chẩn đoán (ICD rút gọn), đơn thuốc, hoá đơn VND.

---

## Chạy thử 60 giây

```bash
cd buoi-03-sql/demo
cp .env.example .env        # (make all tự làm bước này nếu quên)
make all                    # up Postgres -> schema+seed -> queries -> perf -> python -> tests
```

`make all` sẽ: bật `postgres:16` + Adminer, chờ healthy, tạo schema/index/view,
nạp dữ liệu mẫu tất định, chạy 14 truy vấn phân tích, chạy `EXPLAIN ANALYZE`
trước/sau index, chạy demo Python, rồi chạy test SQL + pytest. Kết thúc **xanh**.

Adminer: http://localhost:8081 (System=PostgreSQL, Server=`postgres`,
User=`antam`, Pass=`antam_secret`, DB=`phongkham`).

### Các lệnh lẻ

| Lệnh | Tác dụng |
|------|----------|
| `make up` / `make down` | bật / tắt container |
| `make init` | chạy `01_schema.sql`, `02_indexes.sql`, `06_views.sql` |
| `make seed` | chạy `03_seed.sql` + refresh materialized view |
| `make queries` | chạy `04_queries.sql` (14 truy vấn) |
| `make perf` | chạy `05_performance.sql` (EXPLAIN ANALYZE) |
| `make py` | venv + chạy `src/query_db.py` |
| `make test` | assertion SQL + pytest |
| `make psql` | mở psql tương tác |
| `make clean` | down -v + xoá venv |

`psql` chạy **bên trong container** nên máy host **không cần** cài PostgreSQL.
Chỉ cần Docker + Python 3 (cho phần `make py`/`make test-py`).

---

## Thứ tự chạy file SQL

```
01_schema.sql  -> 02_indexes.sql -> 06_views.sql   (make init)
03_seed.sql                                          (make seed)
04_queries.sql                                       (make queries)
05_performance.sql                                   (make perf)
tests/test_sql.sql                                   (make test-sql)
```

---

## ERD (ASCII)

```
            +------------+            +---------------+
            |  branches  |            |  specialties  |
            +------------+            +---------------+
            | branch_id PK|           | specialty_id PK|
            | code, city |            | name          |
            +-----+------+            +-------+-------+
                  |  ^                        |
        home_branch  | branch_id              | specialty_id
                  |  |                        |
      +-----------v--+-----+        +---------v---------+
      |     patients       |        |      doctors      |
      +--------------------+        +-------------------+
      | patient_id PK (UUID)|       | doctor_id PK      |
      | full_name, gender   |       | full_name         |
      | birth_date, bhyt_card|      | base_fee (VND)    |
      | age_years (GEN)     |       | branch_id FK      |
      +----------+----------+       +---------+---------+
                 |                            |
       patient_id|                  doctor_id |
                 |   +--------------------+   |
                 +-->|    appointments    |<--+
                     +--------------------+
                     | appointment_id PK  |  status: scheduled/
                     | scheduled_at       |  completed/no_show/
                     | status, is_follow_up| cancelled
                     | branch_id FK       |
                     +----+----+-----+----+
        appointment_id|   |    |     |appointment_id
          (1-1 UNIQUE)|   |    |     |(1-1 UNIQUE)
            +---------v+  |    | +---v----------+
            | diagnoses|  |    | |  invoices    |
            +----------+  |    | +--------------+
            | icd_code |  |    | | consult_fee  |
            +----------+  |    | | drug_fee     |
                          |    | | bhyt_covered |
            appointment_id|    | | total_amount |
              (1-1 UNIQUE)|    | |   (GEN)      |
            +-------------v+   | +--------------+
            | prescriptions|   |
            +--------------+   |
            | prescription |   |
            |   _id PK     |   |
            +------+-------+   |
                   |prescription_id
            +------v-------------+
            | prescription_items |
            +--------------------+
            | quantity, unit_price|
            | line_total (GEN)   |
            +--------------------+
```

Quan hệ chính: `branches 1—N doctors`, `branches 1—N patients`,
`specialties 1—N doctors`, `patients 1—N appointments`, `doctors 1—N appointments`,
và `appointments 1—1` với `diagnoses` / `prescriptions` / `invoices` (qua `UNIQUE`).

---

## Điểm nhấn kỹ thuật (để giảng)

- **DDL**: `uuid_generate_v4()` cho `patients`, `CHECK` cho `gender`/`status`/số tiền,
  **generated columns** `age_years`, `line_total`, `total_amount`; `COMMENT ON` khắp nơi.
- **Index** (`02_indexes.sql`): composite `(branch_id, scheduled_at)`,
  **partial** `WHERE status='scheduled'` và `WHERE paid=FALSE`, **GIN `pg_trgm`** cho tìm tên gần đúng.
- **SQL nâng cao** (`04_queries.sql`): `DATE_TRUNC` doanh thu, `LAG` MoM, `RANK` top bác sĩ,
  cohort giữ chân, no-show rate, running total, % đóng góp chi nhánh (window over total),
  `LEFT JOIN ... IS NULL` tìm bệnh nhân chưa tái khám.
- **Hiệu năng** (`05_performance.sql`): `EXPLAIN (ANALYZE, BUFFERS)` trước/sau khi tạo
  composite index; truy vấn `pg_stat_user_indexes` (đúng cột `relname`/`indexrelname`);
  so kích thước partial vs full index.
- **View** (`06_views.sql`): `v_monthly_revenue` (view thường) và
  `v_doctor_kpi` (**materialized view** + unique index để `REFRESH ... CONCURRENTLY`).
- **Python** (`src/query_db.py`): engine pooling, `pandas.read_sql` tham số hoá,
  giao dịch `engine.begin()` ghi `etl_run_log`, in bảng bằng `rich`.

### Dữ liệu mẫu (tất định)

Seed dùng `setseed(0.42)` + công thức modulo nên **lặp lại được**, cho phép test
assert số chính xác: 6 chi nhánh, 8 chuyên khoa, 30 bác sĩ, 500 bệnh nhân,
3000 lịch khám (2100 completed, 300 no_show), 2100 hoá đơn & chẩn đoán, 1000 lượt tái khám.

---

## Cấu trúc thư mục

```
demo/
  README.md  docker-compose.yml  Makefile  .env.example  .gitignore
  sql/   01_schema.sql 02_indexes.sql 03_seed.sql
         04_queries.sql 05_performance.sql 06_views.sql
  src/   query_db.py  requirements.txt
  tests/ test_sql.sql  test_db.py
```
