# Data Engineer: Zero to Hero

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Lessons](https://img.shields.io/badge/bu%E1%BB%95i-9-orange)

> 🇬🇧 *A hands-on Data Engineering course in Vietnamese — from Linux/Shell foundations to Kafka, lakehouse, and Spark, with runnable labs and Vietnam-flavoured sample data (VND, Vietnamese names).*

Khóa học Data Engineering thực chiến, đi từ nền tảng kỹ thuật đến pipeline production. Mỗi buổi gồm phần lý thuyết (~2.5 tiếng) và một **Lab** thực hành (~60 phút) với code chạy được, dữ liệu mẫu kiểu Việt Nam (VND, tên tiếng Việt) và bài tập về nhà.

## Bạn sẽ học được gì

Sau khóa học, bạn có thể: làm việc tự tin trên Linux/WSL2 và viết shell script xử lý dữ liệu; xây ETL pipeline bằng Python (package chuẩn, CLI, `uv`); thiết kế schema và viết SQL nâng cao + SQLAlchemy; dựng REST API có JWT auth; test và đóng gói với Docker; xử lý streaming với Kafka; dựng lakehouse; và chạy batch processing với Spark.

## Chương trình

| Buổi | Chủ đề | Lab / Demo | Thư mục |
|------|--------|-----------|---------|
| [Buổi 1](lessons/buoi-01-linux-shell.md) | Linux, Shell & Dev Environment | CLI Web Crawler bằng Bash | [`buoi-01-linux/`](buoi-01-linux/) |
| [Buổi 2](lessons/buoi-02-python-etl.md) | Python cho Data Engineering | ETL Pipeline (Extract → Transform → Load) | [`buoi-02-python/`](buoi-02-python/) |
| [Buổi 3](lessons/buoi-03-database-sql.md) | Database & SQL | Schema e-commerce + queries nâng cao + SQLAlchemy | [`buoi-03-sql/`](buoi-03-sql/) |
| [Buổi 4](lessons/buoi-04-fastapi.md) | Web API & FastAPI | REST API + JWT + Locust load test | [`buoi-04-fastapi/`](buoi-04-fastapi/) |
| Buổi 5 | Testing & Docker | Demo EdTech "HọcMãi" | [`buoi-05-docker/`](buoi-05-docker/) |
| Buổi 6 | Streaming với Kafka | Demo ride-hailing "XeÔm" | [`buoi-06-kafka/`](buoi-06-kafka/) |
| Buổi 7 | Lakehouse | Demo proptech "NhàTốt" | [`buoi-07-lakehouse/`](buoi-07-lakehouse/) |
| Buổi 8 | Spark Batch (Phần 1) | Demo telco CDR "ViettelX" | [`buoi-08-spark-batch-p1/`](buoi-08-spark-batch-p1/) |
| Buổi 9 | Spark Batch (Phần 2) | Demo banking credit-risk | [`buoi-09-spark-batch-p2/`](buoi-09-spark-batch-p2/) |

> 📝 Giáo trình chi tiết (file trong `lessons/`) hiện có cho buổi 1–4; buổi 5–9 đã có demo chạy được, giáo trình đang hoàn thiện.

## Lộ trình (roadmap)

- **Phase 1 — Engineering Foundations** (buổi 1–5): Linux, Python, SQL, API, Testing & Docker
- **Phase 2 — Streaming, Lakehouse & Big Data** (buổi 6–9): Kafka, lakehouse, Spark batch ← *demo đã sẵn sàng*
- **Phase 3 — Production**: CI/CD, monitoring, orchestration, capstone project

Muốn thực hành thêm? Xem [data-engineering](https://github.com/sophie-nguyenthuthuy/data-engineering) — 93+ project lớn nhỏ kèm test, và [practical-data-engineering-2026](https://github.com/sophie-nguyenthuthuy/practical-data-engineering-2026) — lakehouse end-to-end chạy được trên laptop.

## Cấu trúc repo

```
de-zero-to-hero/
├── lessons/                  # Giáo trình từng buổi (Markdown, tiếng Việt)
├── buoi-01-linux/            # Lab Bash: web crawler, data quality, Makefile
├── buoi-02-python/           # Lab Python: ETL package + CLI (uv project)
├── buoi-03-sql/              # Lab SQL: DDL/DML, queries, SQLAlchemy
├── buoi-04-fastapi/          # Lab API: FastAPI + JWT + Locust
├── buoi-05-docker/           # Demo: testing + Docker (EdTech)
├── buoi-06-kafka/            # Demo: Kafka streaming (ride-hailing)
├── buoi-07-lakehouse/        # Demo: lakehouse (proptech)
├── buoi-08-spark-batch-p1/   # Demo: Spark batch P1 (telco CDR)
└── buoi-09-spark-batch-p2/   # Demo: Spark batch P2 (banking credit-risk)
```

## Cách dùng

Mỗi thư mục lab tự chứa (self-contained). Đọc file giáo trình tương ứng trong `lessons/` trước (nếu có), rồi chạy code trong thư mục lab của buổi đó. Hướng dẫn cài đặt cụ thể (WSL2/Ubuntu, `uv`, PostgreSQL...) nằm ngay trong từng bài.

## Yêu cầu chung

- Ubuntu (WSL2) hoặc EC2 Ubuntu
- Python 3.10+
- Các tool cài thêm theo từng buổi (xem giáo trình)

## Góp ý & lỗi

Phát hiện lỗi trong lab hoặc giáo trình? [Mở issue](../../issues) — mọi góp ý đều được hoan nghênh, kể cả sửa chính tả.

## License

[MIT](LICENSE) — tự do dùng cho học tập và giảng dạy.
