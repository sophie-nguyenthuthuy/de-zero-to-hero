"""Extractor cơ sở + cơ chế khám phá file theo định dạng.

Mỗi extractor đọc theo CHUNK (sinh ra từng list dict) để không nạp cả file
lớn vào RAM — mẫu hình quan trọng trong Data Engineering.
"""

from __future__ import annotations

import abc
from collections.abc import Iterator
from pathlib import Path

from loguru import logger


class BaseExtractor(abc.ABC):
    """Hợp đồng chung cho mọi extractor."""

    #: Đuôi file mà extractor xử lý, ví dụ ``{".csv"}``.
    suffixes: frozenset[str] = frozenset()

    def __init__(self, path: Path, chunk_size: int = 5000) -> None:
        self.path = path
        self.chunk_size = chunk_size

    @abc.abstractmethod
    def extract(self) -> Iterator[list[dict[str, object]]]:
        """Trả về iterator các chunk; mỗi chunk là list các dict bản ghi thô."""
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover - tiện debug
        return f"{type(self).__name__}({self.path.name})"


def discover_extractors(input_dir: Path, chunk_size: int) -> list[BaseExtractor]:
    """Quét thư mục, khớp đuôi file với extractor phù hợp.

    Trả về danh sách extractor đã khởi tạo (sắp xếp theo tên file cho ổn định).
    """
    # Import trễ để tránh vòng lặp import.
    from .csv_extractor import CsvExtractor
    from .jsonl_extractor import JsonlExtractor

    registry: list[type[BaseExtractor]] = [CsvExtractor, JsonlExtractor]
    extractors: list[BaseExtractor] = []

    for file in sorted(input_dir.iterdir()):
        if not file.is_file():
            continue
        for cls in registry:
            if file.suffix.lower() in cls.suffixes:
                extractors.append(cls(file, chunk_size=chunk_size))
                break
        else:
            logger.debug("Bỏ qua file không hỗ trợ: {}", file.name)

    logger.info("Phát hiện {} file hợp lệ trong {}", len(extractors), input_dir)
    return extractors
