"""Fixtures dùng chung cho test: chạy gen->bronze->silver một lần per session.

config.SETTINGS đọc DLV_DATA_DIR *động* nên chỉ cần set env trước khi gọi.
"""

from __future__ import annotations

import os

import pandas as pd
import pytest


@pytest.fixture(scope="session")
def silver_frames(tmp_path_factory) -> dict[str, pd.DataFrame]:
    """Sinh nguồn + bronze + silver vào thư mục tạm, trả về dict DataFrame."""
    data_dir = tmp_path_factory.mktemp("dlv_data")
    os.environ["DLV_DATA_DIR"] = str(data_dir)

    from dulichviet.sources.generate_sources import generate_all
    from dulichviet.transforms.bronze import build_bronze
    from dulichviet.transforms.silver import build_silver

    generate_all()
    build_bronze()
    paths = build_silver()
    return {name: pd.read_parquet(p) for name, p in paths.items()}
