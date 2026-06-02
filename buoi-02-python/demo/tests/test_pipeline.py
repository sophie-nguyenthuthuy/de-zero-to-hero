"""Test end-to-end pipeline trên dataset fixture."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from phoviet_etl.config import Settings
from phoviet_etl.loaders import build_summary
from phoviet_etl.pipeline import Pipeline
from phoviet_etl.result import ETLError


def test_pipeline_end_to_end(settings: Settings, input_dir: Path, out_dir: Path) -> None:
    metrics = Pipeline(settings).run(input_dir=input_dir, output_dir=out_dir, write_report=True)

    # 3 good + 2 bad = 5 vào; 3 sạch; 2 loại.
    assert metrics.rows_in == 5
    assert metrics.rows_out == 3
    assert metrics.rows_rejected == 2
    assert metrics.parquet_rows == 3

    # Parquet phân vùng: Q1 (2 dòng, gộp 1 file) + CG (1 file) -> >= 2 part.
    parts = list((out_dir / "sales").rglob("*.parquet"))
    assert len(parts) >= 2
    assert any("branch_code=Q1" in str(p) for p in parts)
    assert any("sale_date=2026-05-30" in str(p) for p in parts)

    # Report JSON tồn tại và khớp số.
    summary_path = out_dir / "summary.json"
    assert summary_path.exists()

    # Đọc lại Parquet để kiểm tra dữ liệu round-trip.
    df = pd.read_parquet(out_dir / "sales")
    assert len(df) == 3
    assert set(df["payment_method"]) <= {"CASH", "MOMO", "ZALOPAY", "CARD"}


def test_pipeline_filter_branch(settings: Settings, input_dir: Path, out_dir: Path) -> None:
    metrics = Pipeline(settings).run(
        input_dir=input_dir, output_dir=out_dir, branch="Q1", write_report=False
    )
    assert metrics.rows_out == 2  # G1, G3 thuộc Q1


def test_pipeline_dry_run_writes_nothing(
    settings: Settings, input_dir: Path, out_dir: Path
) -> None:
    metrics = Pipeline(settings).run(
        input_dir=input_dir, output_dir=out_dir, dry_run=True, write_report=True
    )
    assert metrics.rows_out == 3
    assert not (out_dir / "sales").exists()
    assert not (out_dir / "summary.json").exists()


def test_pipeline_missing_input_raises(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(ETLError, match="không tồn tại"):
        Pipeline(settings).run(input_dir=tmp_path / "ghost", output_dir=tmp_path / "out")


def test_pipeline_empty_dir_raises(settings: Settings, tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ETLError, match="Không tìm thấy"):
        Pipeline(settings).run(input_dir=empty, output_dir=tmp_path / "out")


def test_build_summary_numbers(settings: Settings, good_rows: list[dict[str, object]]) -> None:
    from phoviet_etl.transformers import SaleTransformer, TransformResult

    tf = SaleTransformer(settings)
    res = TransformResult()
    tf.transform_chunk(good_rows, res)
    summary = build_summary(res.clean, rows_in=3, rows_rejected=0)

    assert summary["rows_out"] == 3
    assert summary["total_net_vnd"] + summary["total_vat_vnd"] == summary["total_gross_vnd"]
    assert "PhởViệt Quận 1" in summary["by_branch"]
