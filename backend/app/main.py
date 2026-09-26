from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from sqlalchemy.orm import sessionmaker

from app.auth.router import AuthNoStoreMiddleware
from app.auth.router import router as auth_router
from app.auth.service import LoginLimiter
from app.catalog.router import CatalogNoStoreMiddleware
from app.catalog.router import router as catalog_router
from app.core.config import Settings
from app.core.database import create_database_engine
from app.core.errors import (
    ApplicationError,
    RequestIdMiddleware,
    register_error_handlers,
)
from app.core.maintenance_lock import storage_lock
from app.core.storage import StorageError
from app.health import router as health_router
from app.maintenance.router import router as system_router
from app.media.router import router as media_router


def create_app(
    settings: Settings | None = None, *, migrations_path: Path | None = None
) -> FastAPI:
    configuration = settings or Settings()
    engine = create_database_engine(configuration)

    def require_startup_storage(request: Request):
        if getattr(request.app.state, "storage_missing_at_start", False):
            if request.url.path == "/health/ready":
                raise ApplicationError(503, "NOT_READY", "服务尚未就绪")
            if request.url.path.startswith(("/api/", "/media/")):
                raise StorageError("数据卷启动时不可用，请初始化后重启 API")

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.storage_missing_at_start = not configuration.data_dir.exists()
        with ExitStack() as stack:
            if configuration.data_dir.exists():
                stack.enter_context(storage_lock(configuration.data_dir))
            try:
                yield
            finally:
                engine.dispose()

    application = FastAPI(
        title="动漫日语学习 API",
        dependencies=[Depends(require_startup_storage)],
        version="0.1.0",
        debug=False,
        docs_url="/docs" if configuration.debug else None,
        redoc_url=None,
        openapi_url="/openapi.json" if configuration.debug else None,
        lifespan=lifespan,
    )
    application.state.settings = configuration
    application.state.database_engine = engine
    application.state.session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        info={"settings": configuration},
    )
    application.state.migrations_path = (
        migrations_path or Path(__file__).resolve().parents[1] / "migrations"
    )
    application.state.login_limiter = LoginLimiter()
    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(AuthNoStoreMiddleware)
    application.add_middleware(CatalogNoStoreMiddleware)
    register_error_handlers(application)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(catalog_router)
    application.include_router(media_router)
    application.include_router(system_router)

    return application


app = create_app()
