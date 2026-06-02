"""Extractor đọc file JSON Lines (JSONL) theo chunk."""

from __future__ import annotations

import json
from collections.abc import Iterator

from loguru import logger

from ..result import ExtractError
from .base import BaseExtractor


class JsonlExtractor(BaseExtractor):
    """Đọc JSONL POS, mỗi dòng là một object JSON, gom theo chunk."""

    suffixes = frozenset({".jsonl", ".ndjson"})

    def extract(self) -> Iterator[list[dict[str, object]]]:
        logger.debug("JSONL extract: {}", self.path)
        buffer: list[dict[str, object]] = []
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ExtractError(
                            f"JSONL hỏng ở {self.path.name}:{lineno}: {exc}"
                        ) from exc
                    buffer.append(record)
                    if len(buffer) >= self.chunk_size:
                        yield buffer
                        buffer = []
            if buffer:
                yield buffer
        except OSError as exc:
            raise ExtractError(f"Không đọc được JSONL {self.path.name}: {exc}") from exc
