"""Cấu hình ứng dụng - đọc từ biến môi trường (.env)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Cấu hình toàn cục, nạp từ biến môi trường.

    Tất cả secret/connection string đều qua env, không hardcode.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Kết nối Postgres
    database_url: str = "postgresql+psycopg2://hocmai:hocmai@localhost:5432/hocmai"

    # Quy tắc nghiệp vụ
    refund_window_days: int = 7  # Cửa sổ hoàn tiền (ngày) kể từ lúc ghi danh
    app_name: str = "HọcMãi API"
    app_env: str = "local"


@lru_cache
def get_settings() -> Settings:
    """Trả về Settings singleton (cache để không đọc env nhiều lần)."""
    return Settings()
