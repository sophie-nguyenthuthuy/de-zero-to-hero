"""App factory ViVí: tạo bảng, seed tuỳ chọn, gắn CORS + routers + health check."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine

# Import models để Base.metadata biết đủ bảng trước khi create_all.
from app.models import Merchant, Transaction, User, Wallet  # noqa: F401
from app.routers import admin, auth, merchants, transfers, wallets
from app.seed import seed_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi động: tạo bảng + seed (nếu bật). Tắt: không cần dọn gì."""
    Base.metadata.create_all(bind=engine)
    if settings.seed_on_startup:
        with SessionLocal() as db:
            seed_if_empty(db)
    yield


def create_app() -> FastAPI:
    """Tạo và cấu hình ứng dụng FastAPI."""
    app = FastAPI(
        title="ViVí - Ví điện tử VN",
        description="Demo Buổi 4 - REST API với FastAPI + PostgreSQL + JWT.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["system"])
    def health() -> dict:
        """Health check đơn giản cho load balancer / docker."""
        return {"status": "ok", "service": "vivi"}

    app.include_router(auth.router)
    app.include_router(wallets.router)
    app.include_router(transfers.router)
    app.include_router(merchants.router)
    app.include_router(admin.router)
    return app


app = create_app()
