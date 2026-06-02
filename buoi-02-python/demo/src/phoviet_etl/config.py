"""Cấu hình ETL dùng pydantic-settings.

Đọc từ biến môi trường (tiền tố ``PHOVIET_``) hoặc file ``.env``.
Tất cả tham số đều có default hợp lý để demo chạy được ngay.
"""

from __future__ import annotations

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Danh mục cố định của chuỗi PhởViệt — dùng để validate/enrich.
KNOWN_BRANCHES: dict[str, str] = {
    "Q1": "PhởViệt Quận 1",
    "CG": "PhởViệt Cầu Giấy",
    "TB": "PhởViệt Tân Bình",
    "HK": "PhởViệt Hoàn Kiếm",
}

KNOWN_PAYMENTS: frozenset[str] = frozenset({"CASH", "MOMO", "ZALOPAY", "CARD"})

# Bản đồ món ăn -> nhóm món, dùng ở bước enrich.
MENU_CATEGORY: dict[str, str] = {
    "Phở bò": "Món chính",
    "Phở gà": "Món chính",
    "Bún chả": "Món chính",
    "Cơm tấm": "Món chính",
    "Bún bò Huế": "Món chính",
    "Trà đá": "Đồ uống",
    "Cà phê sữa đá": "Đồ uống",
    "Nước mía": "Đồ uống",
    "Chả giò": "Món thêm",
    "Nem rán": "Món thêm",
}


class Settings(BaseSettings):
    """Cấu hình toàn cục cho pipeline."""

    model_config = SettingsConfigDict(
        env_prefix="PHOVIET_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    input_dir: str = Field(default="sample", description="Thư mục chứa file POS đầu vào")
    output_dir: str = Field(default="out", description="Thư mục ghi Parquet + report")
    chunk_size: int = Field(default=5000, ge=1, description="Số dòng mỗi chunk")
    log_level: str = Field(default="INFO", description="Mức log loguru")
    valid_vat_rates: list[int] = Field(default=[8, 10], description="Thuế suất VAT hợp lệ (%)")

    @field_validator("valid_vat_rates", mode="before")
    @classmethod
    def _parse_vat(cls, v: object) -> object:
        """Cho phép khai báo dạng "8,10" trong biến môi trường."""
        if isinstance(v, str):
            return [int(x) for x in v.split(",") if x.strip()]
        return v

    @field_validator("log_level")
    @classmethod
    def _upper_level(cls, v: str) -> str:
        return v.upper()


def get_settings() -> Settings:
    """Factory tạo Settings (đọc env/.env mỗi lần gọi)."""
    return Settings()
