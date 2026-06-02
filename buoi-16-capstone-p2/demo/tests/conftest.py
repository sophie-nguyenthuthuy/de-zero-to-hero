"""Fixtures dùng chung: cô lập dữ liệu test vào thư mục tạm (DULICHVIET_DATA_DIR).

Đặt biến môi trường TRƯỚC khi import config -> mọi module dùng chung thư mục tạm,
test không đụng vào data/ thật.
"""

from __future__ import annotations

import importlib
import os

import pytest


@pytest.fixture()
def isolated_data(tmp_path, monkeypatch):
    """Trỏ DATA_DIR vào tmp_path và reload config + module phụ thuộc."""
    monkeypatch.setenv("DULICHVIET_DATA_DIR", str(tmp_path))

    import dulichviet.config as config

    importlib.reload(config)
    config.ensure_dirs()
    return config


@pytest.fixture()
def built_warehouse(isolated_data):
    """Sinh nguồn + chạy batch trong thư mục tạm; trả về (config, kpi)."""
    import importlib

    import dulichviet.batch.generate_sources as gen
    import dulichviet.batch.pipeline as pipeline

    importlib.reload(gen)
    importlib.reload(pipeline)

    gen.generate(n_bookings=600)
    kpi = pipeline.run_batch()
    return isolated_data, kpi


def _ensure_src_on_path():
    # pyproject pythonpath=src lo phần này khi chạy pytest; phòng hờ chạy trực tiếp.
    import sys
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


_ensure_src_on_path()
os.environ.setdefault("PYTHONHASHSEED", "0")
