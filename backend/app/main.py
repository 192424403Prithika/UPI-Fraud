"""UPI FraudWatch FastAPI application entrypoint and lifespan manager."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from app.api import alerts, auth, metrics, model, simulator, transactions, ws
from app.api.deps import hash_password
from app.config import get_settings
from app.core.bayes import BayesFraudModel
from app.core.online_update import load_model_from_db
from app.db import AsyncSessionLocal, init_db
from app.models import ClassTotal, User
from app.seed.generate_training_data import seed_database_from_synthetic
from app.services.broadcaster import Broadcaster
from app.services.ingest import IngestService
from app.services.simulator import SimulatorService


async def _ensure_default_users() -> None:
    """Create default admin (from env), plus demo analyst and viewer accounts if missing."""
    settings = get_settings()
    async with AsyncSessionLocal() as session:
        defaults = [
            (settings.DEFAULT_ADMIN_EMAIL.lower(), settings.DEFAULT_ADMIN_PASSWORD, "admin"),
            ("analyst@fraudwatch.local", "AnalystPass123!", "analyst"),
            ("viewer@fraudwatch.local", "ViewerPass123!", "viewer"),
        ]
        for email, pwd, role in defaults:
            existing = (
                await session.execute(select(User).where(User.email == email))
            ).scalar_one_or_none()
            if existing is None:
                session.add(User(email=email, password_hash=hash_password(pwd), role=role))
        await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB, seed counts if empty, hydrate Bayes model, and start workers."""
    settings = get_settings()
    await init_db()
    await _ensure_default_users()

    async with AsyncSessionLocal() as session:
        total_cnt = (await session.execute(select(func.sum(ClassTotal.count)))).scalar() or 0

    # Auto-seed on first boot if DB has zero model counts
    if total_cnt == 0:
        await seed_database_from_synthetic(sample_txns_to_store=1_500, force=False)

    bayes_model = BayesFraudModel(alpha=settings.LAPLACE_ALPHA)
    async with AsyncSessionLocal() as session:
        await load_model_from_db(session, bayes_model)

    broadcaster = Broadcaster(
        metrics_interval_sec=settings.METRICS_TICK_INTERVAL_SEC,
        redis_url=settings.REDIS_URL,
    )
    await broadcaster.start()

    ingest_service = IngestService(model=bayes_model, broadcaster=broadcaster)
    await ingest_service.start()

    simulator_service = SimulatorService(ingest_service=ingest_service)

    app.state.bayes_model = bayes_model
    app.state.broadcaster = broadcaster
    app.state.ingest_service = ingest_service
    app.state.simulator_service = simulator_service

    try:
        yield
    finally:
        await simulator_service.stop()
        await ingest_service.stop()
        await broadcaster.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_TAGLINE,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(transactions.router, prefix="/api/v1")
    app.include_router(alerts.router, prefix="/api/v1")
    app.include_router(metrics.router, prefix="/api/v1")
    app.include_router(model.router, prefix="/api/v1")
    app.include_router(simulator.router, prefix="/api/v1")
    app.include_router(ws.router)

    @app.get("/", tags=["health"])
    async def root() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "docs": "/docs",
            "health": "/health",
        }

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "app": settings.APP_NAME}

    return app


app = create_app()
