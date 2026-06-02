# Buổi 12 — Orchestration + Data Lineage + Data Quality

Demo **production-grade** cho pipeline xử lý **yêu cầu bồi thường bảo hiểm** của
**BảoHiểmAn**. Mục tiêu: minh hoạ 3 trụ cột của một data platform hiện đại:

1. **Orchestration** — Apache Airflow điều phối pipeline nhiều bước, có
   *retry*, *sensor*, và *branching*.
2. **Data Lineage** — OpenLineage emit sự kiện về **Marquez** để vẽ đồ thị
   nguồn gốc dữ liệu (dataset nào sinh ra từ dataset nào, qua job nào).
3. **Data Quality** — bộ kiểm tra chất lượng (Great Expectations-style /
   Soda-style) đóng vai **cổng (gate)**: dữ liệu bẩn vượt ngưỡng sẽ **làm
   pipeline rẽ nhánh quarantine** thay vì publish báo cáo sai.

> Triết lý thiết kế: **logic nghiệp vụ tách rời scheduler**. Mỗi bước là một
> hàm Python thuần trong `src/claims/tasks/`, unit-test được mà **không cần
> Airflow**. DAG chỉ "đấu dây" (wiring) các hàm này. Nhờ vậy bạn chạy thử toàn
> bộ pipeline bằng `make run-local` mà **không cần Docker/Airflow**.

---

## 1. Kiến trúc pipeline (ASCII DAG)

```
                         ┌─────────────┐
                         │   ingest    │  đọc raw CSV -> staging records
                         └──────┬──────┘
                                │
                       ┌────────▼────────┐
                       │  wait_for_raw   │  FileSensor (poke) đợi file raw
                       └────────┬────────┘
                                │
                       ┌────────▼────────┐
                       │    validate     │  DQ GATE: schema/range/null/
                       │  (data quality) │  referential/unique
                       └────────┬────────┘
                                │
                       ┌────────▼────────┐
                       │     branch      │  BranchPythonOperator
                       └───┬─────────┬───┘
              gate PASS    │         │   gate FAIL (lỗi > 15%)
                  ┌────────▼──┐   ┌──▼────────────┐
                  │  enrich   │   │  quarantine   │  tách bản ghi bẩn,
                  └────┬──────┘   └──────┬────────┘  KHÔNG publish
                       │                 │
                  ┌────▼──────┐          │
                  │  anomaly  │  flag    │
                  └────┬──────┘          │
                       │                 │
                  ┌────▼──────┐          │
                  │ aggregate │          │
                  └────┬──────┘          │
                       │                 │
                  ┌────▼──────┐          │
                  │  publish  │          │
                  └────┬──────┘          │
                       │                 │
                   ┌───▼─────────────────▼───┐
                   │          done           │  NONE_FAILED_MIN_ONE_SUCCESS
                   └─────────────────────────┘
```

### Các bước & file logic (thuần Python, test riêng)

| Task        | File                              | Vai trò |
|-------------|-----------------------------------|---------|
| `ingest`    | `src/claims/tasks/ingest.py`      | Đọc raw CSV -> staging records, ép kiểu số |
| `validate`  | `src/claims/tasks/validate.py`    | **DQ gate**: 5 nhóm luật R1–R5, trả `ValidationReport` |
| `enrich`    | `src/claims/tasks/enrich.py`      | Join `policy_dim`, derive `loss_ratio`, `province` |
| `anomaly`   | `src/claims/tasks/anomaly.py`     | Gắn cờ outlier amount / tần suất cao / loss_ratio cao |
| `aggregate` | `src/claims/tasks/aggregate.py`   | Payout theo loại/tháng, `approval_rate`, anomaly summary |

---

## 2. Airflow: DAG / task / retry / sensor / branch

File DAG: `dags/claims_pipeline.py`.

- **DAG**: đồ thị có hướng không chu trình (Directed Acyclic Graph) mô tả thứ
  tự phụ thuộc giữa các task. Ở đây: `ingest >> wait_for_raw >> validate >>
  branch >> ...`.
- **Task**: một đơn vị công việc. Mỗi task ở đây là `PythonOperator` gọi đúng
  hàm trong `src/claims/tasks/`.
- **Retry**: `default_args` đặt `retries=2`, `retry_delay=2 phút`,
  `retry_exponential_backoff=True` — task lỗi tạm thời (mạng, DB) sẽ tự thử lại.
- **Sensor**: `FileSensor(wait_for_raw, mode="poke")` — *poke* định kỳ tới khi
  file `claims_raw.csv` xuất hiện rồi mới cho `validate` chạy. (Đây là kiểu
  "đợi điều kiện bên ngoài" rất hay gặp khi nguồn dữ liệu đến bất đồng bộ.)
- **Branch**: `BranchPythonOperator(branch)` đọc kết quả DQ gate từ XCom:
  - gate **PASS** -> đi nhánh `enrich -> anomaly -> aggregate -> publish`.
  - gate **FAIL** -> đi nhánh `quarantine` (không publish báo cáo sai).
  - `done` dùng `TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS` để hội tụ 2 nhánh.

> **Guarded import**: mọi `import airflow ...` nằm trong `try/except ImportError`.
> Khi máy **không cài Airflow**, file DAG vẫn import được (đặt `dag = None`) nên
> `make lint`/CI không lỗi, còn logic vẫn test qua `src/claims/tasks/*`.

---

## 3. Data Lineage: OpenLineage -> Marquez

- **OpenLineage** là chuẩn mở để mô tả lineage: mỗi job phát `RunEvent`
  (START/COMPLETE/FAIL) kèm danh sách **inputs**/**outputs** (dataset).
- **Marquez** là server thu thập & trực quan hoá các sự kiện đó thành đồ thị.
- Trong demo:
  - Khi chạy trên **Airflow**, provider `apache-airflow-providers-openlineage`
    tự động emit lineage (cấu hình qua `AIRFLOW__OPENLINEAGE__TRANSPORT` trỏ về
    `http://marquez:5000` — xem `docker-compose.yml`).
  - Khi chạy `run_local`, helper mỏng `src/claims/lineage.py` bọc mỗi task bằng
    context manager `lineage_run(...)`. Nếu có `OPENLINEAGE_URL` + SDK thì emit
    thật; nếu không thì **no-op** (chỉ in `[lineage:noop] ...`) — pipeline không
    bao giờ vỡ vì thiếu server lineage.

Lineage thu được (dataset hợp lý cho demo):
`claims_staging -> validate -> {claims_valid, claims_quarantine} -> enrich ->
claims_enriched -> anomaly -> claims_flagged -> aggregate -> payout_report`.

Xem đồ thị tại **http://localhost:3000** (Marquez web) sau khi chạy DAG.

---

## 4. Data Quality gate

Implementation "thật" dùng trong pipeline: `src/claims/tasks/validate.py`.
Bản **khai báo** (declarative, để dạy & map sang GE/Soda):
`quality/expectations.py`.

Năm nhóm luật:

| Mã   | Luật             | Ví dụ vi phạm |
|------|------------------|---------------|
| R1   | schema/enum      | `insurance_type` = `du_lich` (không thuộc {xe, suc_khoe, nha}) |
| R2   | range            | `claim_amount` âm, = 0, hoặc > 5 tỷ VND |
| R3   | not-null         | thiếu `claim_id` / `policy_no` |
| R4   | referential      | `policy_no` không có trong `policy_dim` |
| R5   | unique           | trùng `claim_id` |

**Cách gate hoạt động**: `validate_claims()` gom tất cả bản ghi lỗi, tính
`bad_ratio`. Nếu `bad_ratio > MAX_BAD_RECORD_RATIO` (mặc định **15%**) thì:
- `report.passed == False` -> DAG rẽ nhánh **quarantine**.
- hoặc gọi `report.assert_gate()` để **raise `DataQualityError`** (kiểu
  "fail loud", dừng hẳn run).

Tương đương Soda (`quality/expectations.py` có comment YAML mẫu) và Great
Expectations (suite `CLAIMS_EXPECTATION_SUITE` ánh xạ 1-1 các expectation).

---

## 5. Chạy thử KHÔNG cần Airflow (`run_local`)

Không cần Docker, không cần Airflow — chỉ cần Python 3.10+:

```bash
make run-local      # dữ liệu CÓ bản ghi bẩn -> DQ gate FAIL -> nhánh quarantine
make run-clean      # dữ liệu sạch          -> DQ gate PASS -> publish payout report
make dq             # in kết quả bộ DQ expectations (declarative)
make test           # unit test toàn bộ task (pytest)
make lint           # ruff (hoặc fallback py_compile nếu chưa cài ruff)
make all            # lint + test + run-local
```

- `make run-local` minh hoạ **branch quarantine**: dữ liệu mẫu cố ý nhồi bản ghi
  bẩn vượt 15% -> gate FAIL -> in danh sách bản ghi bị cách ly kèm lý do.
- `make run-clean` chạy trọn nhánh chính và **in payout report** (JSON).

---

## 6. Chạy đầy đủ với Airflow + Marquez (cần Docker)

```bash
cp .env.example .env
make init      # khởi tạo Airflow metadata DB + user admin/admin (chạy 1 lần)
make up        # bật postgres + marquez(+web) + airflow webserver/scheduler
make config    # (tuỳ chọn) kiểm tra docker-compose hợp lệ

# Mở UI:
#   Airflow:  http://localhost:8080   (admin / admin)
#   Marquez:  http://localhost:3000

make trigger   # trigger DAG claims_pipeline
make down      # tắt toàn bộ stack
```

Trong Airflow UI: bật (unpause) DAG `claims_pipeline`, trigger, xem Graph view
để thấy `branch` rẽ nhánh. Sang Marquez để xem đồ thị lineage được emit tự động.

---

## 7. Cấu trúc thư mục

```
demo/
├── README.md                  # tài liệu này
├── docker-compose.yml         # airflow + postgres + marquez(+web), OpenLineage wired
├── .env.example               # mẫu biến môi trường
├── .gitignore
├── Makefile                   # up/down/init/trigger/run-local/dq/test/lint/clean/all
├── pyproject.toml             # cấu hình pytest + ruff
├── dags/
│   └── claims_pipeline.py     # Airflow DAG (guarded import) — chỉ wiring
├── src/claims/
│   ├── config.py              # tham số tập trung (ngưỡng DQ/anomaly, paths)
│   ├── generate_claims.py     # sinh claims VN + policy dim (có bản ghi bẩn cố ý)
│   ├── lineage.py             # OpenLineage emit helpers (no-op nếu thiếu server)
│   ├── run_local.py           # chạy pipeline tuần tự, không cần Airflow
│   └── tasks/                 # ingest / validate / enrich / anomaly / aggregate
├── quality/
│   └── expectations.py        # DQ rules khai báo (GE-style) + comment Soda YAML
└── tests/
    ├── test_validate.py       # DQ gate: sạch PASS, bẩn flag + raise
    ├── test_anomaly.py        # outlier / tần suất / loss_ratio
    ├── test_aggregate.py      # payout & approval_rate (exact)
    └── fixtures/              # dữ liệu mẫu cho test
```
