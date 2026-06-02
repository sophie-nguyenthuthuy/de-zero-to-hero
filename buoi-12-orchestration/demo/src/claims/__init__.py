"""BảoHiểmAn claims pipeline — package gốc.

Mỗi bước pipeline là một hàm Python thuần (pure function), import được và
unit-test được mà KHÔNG cần Airflow. DAG chỉ "đấu dây" (wire) các hàm này.
"""

__all__ = ["config"]
