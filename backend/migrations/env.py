from alembic import context
from sqlalchemy import URL

from app.auth import models  # noqa: F401
from app.catalog import models as catalog_models  # noqa: F401
from app.core.config import Settings
from app.core.database import Base, create_database_engine
from app.core.maintenance_lock import storage_lock
from app.core.storage import StorageError, initialize_storage
from app.maintenance import models as maintenance_models  # noqa: F401
from app.media import models as media_models  # noqa: F401

config = context.config
settings = config.attributes.get("settings") or Settings()
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    # 生成 SQL 不执行磁盘初始化；真正的迁移由在线 CLI 显式运行。
    url = URL.create(
        "sqlite+pysqlite", database=str(settings.data_dir / "current/app.db")
    )
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    if settings.data_dir.is_symlink():
        raise StorageError("数据卷不能是符号链接")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with storage_lock(settings.data_dir, exclusive=True):
        initialize_storage(settings.data_dir)
        engine = create_database_engine(settings)
        try:
            with engine.connect() as connection:
                context.configure(
                    connection=connection,
                    target_metadata=target_metadata,
                    render_as_batch=True,
                    compare_type=True,
                )
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
