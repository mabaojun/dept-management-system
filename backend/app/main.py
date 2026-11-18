import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api import (
    analysis,
    auth,
    config_api,
    dashboard,
    knowledge,
    reports,
    tasks,
    users,
    weather,
    worklogs,
)
from app.core.config import get_settings
from app.db.base import Base, SessionLocal, engine
from app.db.seed import seed_admin
from app.models import (  # noqa: F401 确保模型注册
    KnowledgeFile,
    KnowledgeItem,
    PerformanceReview,
    PeriodReport,
    Task,
    TaskChangeLog,
    TaskDifficultyScore,
    User,
    UserAiConfig,
    WeatherReport,
    WorkLog,
)
from app.services.scheduler import scheduler_loop
from app.services.storage import upload_dir

logging.basicConfig(level=logging.INFO)

# 轻量迁移：旧库缺列时补充（SQLite/PostgreSQL 通用写法）
_MIGRATIONS: dict[str, str] = {
    "tasks.archived": "ALTER TABLE tasks ADD COLUMN archived BOOLEAN NOT NULL DEFAULT FALSE",
    "tasks.progress": "ALTER TABLE tasks ADD COLUMN progress TEXT NOT NULL DEFAULT ''",
    "tasks.difficulty_process": "ALTER TABLE tasks ADD COLUMN difficulty_process INTEGER NOT NULL DEFAULT 3",
    "tasks.difficulty_cross_dept": "ALTER TABLE tasks ADD COLUMN difficulty_cross_dept INTEGER NOT NULL DEFAULT 3",
    "tasks.difficulty_client": "ALTER TABLE tasks ADD COLUMN difficulty_client INTEGER NOT NULL DEFAULT 3",
    "tasks.difficulty_scored_at": "ALTER TABLE tasks ADD COLUMN difficulty_scored_at TIMESTAMP",
    "tasks.difficulty_source": "ALTER TABLE tasks ADD COLUMN difficulty_source VARCHAR(16) NOT NULL DEFAULT ''",
    "tasks.difficulty_reason": "ALTER TABLE tasks ADD COLUMN difficulty_reason TEXT NOT NULL DEFAULT ''",
    "tasks.difficulty_digest": "ALTER TABLE tasks ADD COLUMN difficulty_digest VARCHAR(64) NOT NULL DEFAULT ''",
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    upload_dir()  # 确保知识附件目录存在
    inspector = inspect(engine)
    for table, ddl in _MIGRATIONS.items():
        table_name, column = table.split(".")
        if table_name in inspector.get_table_names():
            columns = {c["name"] for c in inspector.get_columns(table_name)}
            if column not in columns:
                with engine.begin() as conn:
                    conn.execute(text(ddl))
    with SessionLocal() as db:
        seed_admin(db)
    scheduler = asyncio.create_task(scheduler_loop())
    yield
    scheduler.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for r in (
        auth,
        users,
        tasks,
        worklogs,
        analysis,
        dashboard,
        reports,
        config_api,
        knowledge,
        weather,
    ):
        app.include_router(r.router, prefix="/api")
    return app


app = create_app()


@app.get("/api/health")
def health():
    return {"status": "ok"}
