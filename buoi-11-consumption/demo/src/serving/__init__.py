"""SiêuThịMini - Serving / Consumption layer (Buổi 11).

Package gồm:
- config: cấu hình đường dẫn, hằng số sinh dữ liệu.
- generate_data: sinh dữ liệu bán hàng VN ra CSV/Parquet.
- build_duckdb: nạp dữ liệu, dựng star schema + marts trong DuckDB (bản chạy được, không cần Docker).
- query_api: API phục vụ các mart đã pre-aggregate.
- semantic: semantic layer - định nghĩa metric dùng chung cho API + test.
"""

__all__ = ["config", "generate_data", "build_duckdb", "query_api", "semantic"]
