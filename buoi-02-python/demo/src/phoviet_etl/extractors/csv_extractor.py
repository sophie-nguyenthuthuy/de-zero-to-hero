"""Extractor đọc file CSV theo chunk bằng pandas."""

from __future__ import annotations

from collections.abc import Iterator

import pandas as pd
from loguru import logger

from ..result import ExtractError
from .base import BaseExtractor


class CsvExtractor(BaseExtractor):
    """Đọc CSV POS theo từng chunk ``chunk_size`` dòng."""

    suffixes = frozenset({".csv"})

    def extract(self) -> Iterator[list[dict[str, object]]]:
        logger.debug("CSV extract: {}", self.path)
        try:
            reader = pd.read_csv(
                self.path,
                dtype=str,  # đọc thô dạng chuỗi, ép kiểu ở transformer
                chunksize=self.chunk_size,
                keep_default_na=False,
            )
            for frame in reader:
                yield frame.to_dict(orient="records")
        except (OSError, pd.errors.ParserError) as exc:
            raise ExtractError(f"Không đọc được CSV {self.path.name}: {exc}") from exc
