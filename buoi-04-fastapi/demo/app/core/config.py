"""Cấu hình ứng dụng đọc từ biến môi trường (.env) qua pydantic-settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Toàn bộ cấu hình runtime. Đọc tự động từ .env hoặc môi trường."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SQLite mặc định để dev/test nhanh; docker-compose ghi đè bằng PostgreSQL.
    database_url: str = "sqlite:///./vivi.db"

    jwt_secret: str = "change-me-dev-only-0123456789abcdef0123456789abcdef"
    jwt_algorithm: str = "HS256"
    jwt_expire_min: int = 60

    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    seed_on_startup: int = 1

    @property
    def cors_origin_list(self) -> list[str]:
        """Tách chuỗi CORS_ORIGINS thành list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
