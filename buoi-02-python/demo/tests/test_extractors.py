"""Test các extractor CSV/JSONL + cơ chế discover."""

from __future__ import annotations

from pathlib import Path

import pytest

from phoviet_etl.extractors import (
    CsvExtractor,
    JsonlExtractor,
    discover_extractors,
)
from phoviet_etl.result import ExtractError


def test_discover_finds_both(input_dir: Path) -> None:
    extractors = discover_extractors(input_dir, chunk_size=10)
    kinds = {type(e).__name__ for e in extractors}
    assert kinds == {"CsvExtractor", "JsonlExtractor"}


def test_csv_chunking(input_dir: Path) -> None:
    ext = CsvExtractor(input_dir / "pos.csv", chunk_size=1)
    chunks = list(ext.extract())
    assert len(chunks) == 2  # 2 dòng, chunk=1
    assert all(len(c) == 1 for c in chunks)
    assert chunks[0][0]["txn_id"] == "G1"


def test_jsonl_chunking(input_dir: Path) -> None:
    ext = JsonlExtractor(input_dir / "pos.jsonl", chunk_size=2)
    rows = [r for chunk in ext.extract() for r in chunk]
    assert len(rows) == 3  # 1 good + 2 bad
    assert rows[0]["txn_id"] == "G3"


def test_jsonl_corrupt_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(ExtractError, match="JSONL hỏng"):
        list(JsonlExtractor(bad).extract())


def test_csv_missing_file_raises(tmp_path: Path) -> None:
    ext = CsvExtractor(tmp_path / "khong-ton-tai.csv")
    with pytest.raises(ExtractError):
        list(ext.extract())
