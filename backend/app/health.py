from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import Engine

from app.core.config import Settings
from app.core.errors import ApplicationError, ErrorResponse
from app.core.storage import (
    StorageError,
    resolve_storage,
    verify_database_writable,
    verify_directory_writable,
)

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: str


def verify_readiness(settings: Settings, engine: Engine, migrations_path: Path) -> None:
    layout = resolve_storage(settings.data_dir)
    config = Config()
    config.set_main_option("script_location", str(migrations_path))
    expected_heads = set(ScriptDirectory.from_config(config).get_heads())
    if not expected_heads:
        raise StorageError("尚无数据库迁移版本")

    verify_database_writable(layout.database_path)
    verify_directory_writable(layout.generation_dir)
    verify_directory_writable(layout.media_dir)
    with engine.connect() as connection:
        # 实际取得写事务锁，不能只以 SELECT 成功推断 SQLite 可写。
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            current_heads = set(
                MigrationContext.configure(connection).get_current_heads()
            )
            if current_heads != expected_heads:
                raise StorageError("数据库结构版本尚未就绪")
        finally:
            connection.rollback()


@router.get("/live", response_model=HealthResponse)
def live() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={503: {"model": ErrorResponse, "description": "服务尚未就绪"}},
)
def ready(request: Request) -> HealthResponse:
    try:
        verify_readiness(
            request.app.state.settings,
            request.app.state.database_engine,
            request.app.state.migrations_path,
        )
    except Exception as exc:
        raise ApplicationError(503, "NOT_READY", "服务尚未就绪") from exc
    return HealthResponse(status="ready")
