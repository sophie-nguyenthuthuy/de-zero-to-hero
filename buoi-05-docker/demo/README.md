# HọcMãi API — Demo Buổi 5: Testing & Docker

Dịch vụ **ghi danh khoá học + theo dõi tiến độ** cho nền tảng EdTech "HọcMãi"
(FastAPI + SQLAlchemy 2 + Postgres). Mục tiêu của demo **không phải** là tính
năng, mà là minh hoạ **một bộ kiểm thử & đóng gói container hoàn chỉnh, chuẩn
production**: kim tự tháp test (unit / integration / e2e), fixtures, parametrize,
markers, mocking, freezegun, factory-boy, testcontainers, coverage gate,
Dockerfile multi-stage, docker-compose, pre-commit và GitHub Actions CI.

---

## 1. Kiến trúc

```
app/
  config.py        # Settings qua .env (pydantic-settings)
  db.py            # engine / session / Base ORM
  models.py        # Student, Course, Lesson, Enrollment, Progress, Payment
  schemas.py       # Pydantic v2 DTO
  services/
    enroll_service.py   # LOGIC NGHIỆP VỤ (ngôi sao của unit test)
    exceptions.py       # DomainError -> map HTTP code
  routers/         # courses, enrollments, progress
  main.py          # app factory + /health (cho Docker HEALTHCHECK)
```

Tầng `services` tách thành 2 nhóm:
- **Rule thuần** (`check_capacity`, `is_within_refund_window`,
  `progress_percent`, `is_certificate_eligible`…): không chạm DB → **unit-test**
  cực nhanh bằng giá trị + mock.
- **Orchestration** (`enroll`, `refund`, `mark_lesson_complete`…): dùng
  `Session` thật → **integration / e2e**.

**Quy tắc nghiệp vụ minh hoạ:** cấm ghi danh trùng, giới hạn sức chứa
(capacity), cửa sổ hoàn tiền 7 ngày, tính % tiến độ và cấp chứng chỉ khi đạt
100%.

---

## 2. Kim tự tháp test (Test Pyramid)

```
            ▲  ít test, chậm, đắt
           ╱ ╲
          ╱E2E╲          tests/e2e/    @pytest.mark.e2e
         ╱─────╲         Luồng đầy đủ qua HTTP API + Postgres thật.
        ╱       ╲        Ghi danh -> học hết bài -> 100% -> chứng chỉ.
       ╱ INTEGRA ╲
      ╱  -TION    ╲      tests/integration/  @pytest.mark.integration
     ╱─────────────╲     Service + Repository + API chạm Postgres THẬT
    ╱               ╲    (bật qua testcontainers). Kiểm ràng buộc unique,
   ╱      UNIT       ╲   capacity, refund, idempotent...
  ╱───────────────────╲ tests/unit/   @pytest.mark.unit
 ╱  nhiều test, nhanh, ╲ Rule thuần + mock Session (unittest.mock),
╱   rẻ, không cần Docker╲ parametrize, freezegun. Chạy luôn, mọi nơi.
─────────────────────────
```

| Tier | Thư mục | Marker | Cần Docker? | Kiểm tra điều gì |
|------|---------|--------|-------------|------------------|
| **Unit** | `tests/unit/` | `unit` | Không | Logic thuần, mock, biên (parametrize), thời gian (freezegun) |
| **Integration** | `tests/integration/` | `integration` | Có (testcontainers) | Service/API + Postgres thật, ràng buộc DB |
| **E2E** | `tests/e2e/` | `e2e` | Có | Luồng nghiệp vụ đầu-cuối qua HTTP |

### Chạy theo từng tier (lọc bằng marker)

```bash
pytest -m unit                 # chỉ unit (nhanh, không cần Docker)
pytest -m integration          # chỉ integration (cần Docker)
pytest -m e2e                  # chỉ e2e (cần Docker)
pytest -m "unit or integration"
pytest -m "not e2e"
```

Nếu **không có Docker**, các test integration/e2e **tự động SKIP** (xem
`requires_docker` trong `tests/conftest.py`), không làm đỏ pipeline cục bộ.

---

## 3. Chạy thử 60 giây

```bash
cd buoi-05-docker/demo

# (1) Cài đặt (nên dùng venv)
python -m venv .venv && source .venv/bin/activate
make install

# (2) Tier unit — luôn chạy, không cần Docker (~1s)
make test-unit

# (3) Lint + type
make lint
make type

# (4) Nếu có Docker: integration + e2e + coverage gate 85%
make test          # tự dò Docker; có Docker -> chạy hết kèm coverage

# (5) Đóng gói: build image multi-stage + chạy compose
make build
make up            # app: http://localhost:8000/health  (docs: /docs)
make down
```

`make all` = `install → lint → type → test → build` (toàn bộ quy trình).

---

## 4. Các kỹ thuật test được minh hoạ

- **Fixtures** (`tests/conftest.py`):
  - `pg_engine` (scope=session): bật **1 Postgres thật** bằng *testcontainers*.
  - `db_session`: mỗi test bọc trong **transaction + SAVEPOINT** rồi
    **ROLLBACK** → cách ly tuyệt đối, không cần TRUNCATE.
  - `client`: `TestClient` FastAPI, **override `get_db`** trỏ vào session test.
- **parametrize**: nhiều ca biên cho capacity, refund window, % tiến độ.
- **markers**: `unit` / `integration` / `e2e` khai báo trong `pyproject.toml`
  (bật `--strict-markers` để chặn marker gõ sai).
- **mocking** (`unittest.mock`): mock `Session` và patch
  `_already_enrolled` / `_active_count` để test `enroll()` **không cần DB**.
- **freezegun** (`pytest-freezegun` → fixture `freezer`): đóng băng thời gian
  cho test cửa sổ hoàn tiền.
- **factory-boy**: `StudentFactory`, `CourseFactory`, `LessonFactory` sinh dữ
  liệu mẫu VN, gắn session động qua `bind_session`.
- **coverage gate**: `fail_under = 85` trong `[tool.coverage.report]`.

---

## 5. Docker

**Dockerfile multi-stage:**
- **builder**: cài `build-essential`, `libpq-dev`, biên dịch deps vào `/install`.
- **runtime**: `python:3.12-slim`, chỉ thêm `libpq5` + `curl`, **user non-root**
  (`appuser` uid 10001), **HEALTHCHECK** gọi `/health`. Image cuối nhỏ vì
  không mang theo toolchain biên dịch.

```bash
make build                      # docker build -t hocmai-api:latest .
docker compose config           # kiểm tra cú pháp compose
make up                         # app + postgres (healthcheck + depends_on)
```

`docker-compose.test.yml` chỉ bật Postgres (cổng 5433) cho ai muốn chạy
integration test **không** qua testcontainers.

---

## 6. CI (GitHub Actions) — `.github/workflows/ci.yml`

- **Matrix** Python `3.11` & `3.12`.
- Service **postgres:16** kèm healthcheck; `DATABASE_URL` trỏ vào service.
- Các bước: `ruff check` + `ruff format --check` → `mypy` → `pytest` với
  **coverage gate 85%** → upload `coverage.xml`.
- Job `docker` (chạy sau khi test pass) **build image multi-stage** với cache
  buildx (`type=gha`).

---

## 7. Lệnh Makefile

| Lệnh | Tác dụng |
|------|----------|
| `make install` | Cài app + dev deps |
| `make test-unit` / `test-int` / `test-e2e` | Chạy từng tier |
| `make test` | Unit luôn + integration/e2e nếu có Docker + coverage |
| `make cov` | Coverage (term + xml) |
| `make lint` / `make type` | ruff / mypy |
| `make build` / `make up` / `make down` | Docker image / compose up / down |
| `make ci` | Mô phỏng pipeline CI cục bộ |
| `make clean` | Dọn cache |
| `make all` | install + lint + type + test + build |
