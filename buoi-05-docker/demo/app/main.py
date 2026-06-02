"""Điểm khởi tạo FastAPI app cho HọcMãi."""

from __future__ import annotations

from fastapi import FastAPI

from app.config import get_settings
from app.routers import courses, enrollments, progress


def create_app() -> FastAPI:
    """App factory - tiện cho test (mỗi test có thể tạo app riêng)."""
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")

    app.include_router(courses.router)
    app.include_router(enrollments.router)
    app.include_router(progress.router)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        """Healthcheck dùng cho Docker HEALTHCHECK & load balancer."""
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()
