"""DuLịchViệt — Capstone Part 2 (Buổi 16 / Demo Day).

Nền tảng du lịch VN kiểu Traveloka. Gói này gộp 5 lớp:
- batch:        bronze/silver/gold trên DuckDB -> marts.
- streaming:    mô phỏng sự kiện đặt phòng + clickstream -> KPI real-time.
- quality:      cổng chất lượng dữ liệu (DQ gate) cho batch & stream.
- lineage:      bắt lineage (nodes/edges) -> lineage.json + ASCII.
- orchestration:DAG + runner tự viết, nối batch + stream + serving.
- serving:      FastAPI + dashboard HTML đọc marts & live KPIs.
"""

__version__ = "0.16.0"
