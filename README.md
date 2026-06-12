# Data Engineer: Zero to Hero

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Lessons](https://img.shields.io/badge/ph%E1%BA%ADn%201-4%20bu%E1%BB%95i-orange)

> 🇬🇧 *A hands-on Data Engineering course in Vietnamese — from Linux/Shell foundations to production pipelines, with runnable labs and Vietnam-flavoured sample data (VND, Vietnamese names).*

Khóa học Data Engineering thực chiến, đi từ nền tảng kỹ thuật đến pipeline production. Mỗi buổi gồm phần lý thuyết (~2.5 tiếng) và một **Lab** thực hành (~60 phút) với code chạy được, dữ liệu mẫu kiểu Việt Nam (VND, tên tiếng Việt) và bài tập về nhà.

## Bạn sẽ học được gì

Sau Phase 1, bạn có thể: làm việc tự tin trên Linux/WSL2 và viết shell script xử lý dữ liệu; xây ETL pipeline bằng Python (package chuẩn, CLI, `uv`); thiết kế schema và viết SQL nâng cao + SQLAlchemy; và dựng REST API có JWT auth, kiểm tra tải bằng Locust. Tổng thời gian: ~14 tiếng (4 buổi × 3.5 tiếng).

## Phase 1 — Engineering Foundations

| Buổi | Chủ đề | Lab chính | Thư mục |
|------|--------|-----------|---------|
| [Buổi 1](lessons/buoi-01-linux-shell.md) | Linux, Shell & Dev Environment | CLI Web Crawler bằng Bash | [`buoi-01-linux/`](buoi-01-linux/) |
| [Buổi 2](lessons/buoi-02-python-etl.md) | Python cho Data Engineering | ETL Pipeline (Extract → Transform → Load) | [`buoi-02-python/`](buoi-02-python/) |
| [Buổi 3](lessons/buoi-03-database-sql.md) | Database & SQL | Schema e-commerce + queries nâng cao + SQLAlchemy | [`buoi-03-sql/`](buoi-03-sql/) |
| [Buổi 4](lessons/buoi-04-fastapi.md) | Web API & FastAPI | REST API + JWT + Locust load test | [`buoi-04-fastapi/`](buoi-04-fastapi/) |
| Buổi 5 | Testing & Docker | _(sắp ra mắt)_ | — |

## Lộ trình (roadmap)

- **Phase 1 — Engineering Foundations** (buổi 1–5): Linux, Python, SQL, API, Testing & Docker ← *bạn đang ở đây*
- **Phase 2 — Pipelines & Orchestration**: Airflow/Dagster, dlt, data quality, lakehouse cơ bản
- **Phase 3 — Production**: streaming (Kafka), CI/CD, monitoring, capstone project

Muốn thực hành thêm? Xem [data-engineering](https://github.com/sophie-nguyenthuthuy/data-engineering) — 93+ project lớn nhỏ kèm test, và [practical-data-engineering-2026](https://github.com/sophie-nguyenthuthuy/practical-data-engineering-2026) — lakehouse end-to-end chạy được trên laptop.

## Cấu trúc repo

```
de-zero-to-hero/
├── lessons/                # Giáo trình từng buổi (Markdown, tiếng Việt)
├── buoi-01-linux/          # Lab Bash: web crawler, data quality, Makefile
├── buoi-02-python/         # Lab Python: ETL package + CLI (uv project)
├── buoi-03-sql/            # Lab SQL: DDL/DML, queries, SQLAlchemy
└── buoi-04-fastapi/        # Lab API: FastAPI + JWT + Locust
```

## Cách dùng

Mỗi thư mục lab tự chứa (self-contained). Đọc file giáo trình tương ứng trong `lessons/` trước, rồi chạy code trong thư mục lab của buổi đó. Hướng dẫn cài đặt cụ thể (WSL2/Ubuntu, `uv`, PostgreSQL...) nằm ngay trong từng bài.

## Yêu cầu chung

- Ubuntu (WSL2) hoặc EC2 Ubuntu
- Python 3.10+
- Các tool cài thêm theo từng buổi (xem giáo trình)

## Góp ý & lỗi

Phát hiện lỗi trong lab hoặc giáo trình? [Mở issue](../../issues) — mọi góp ý đều được hoan nghênh, kể cả sửa chính tả.

## License

[MIT](LICENSE) — tự do dùng cho học tập và giảng dạy.
