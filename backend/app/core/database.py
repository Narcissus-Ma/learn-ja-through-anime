import sqlite3
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import resolve_storage


class Base(DeclarativeBase):
    """所有后续模型共用此 metadata，结构变更只通过 Alembic。"""


def create_database_engine(settings: Settings) -> Engine:
    def connect() -> sqlite3.Connection:
        layout = resolve_storage(settings.data_dir)
        connection = sqlite3.connect(
            f"{layout.database_path.as_uri()}?mode=rw",
            uri=True,
            timeout=5,
            check_same_thread=False,
        )
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=5000")
            connection.execute("PRAGMA journal_mode=WAL")
        except Exception:
            connection.close()
            raise
        return connection

    # 每次连接重验受控布局；空卷不会因应用启动或请求而被创建。
    return create_engine("sqlite+pysqlite://", creator=connect, poolclass=NullPool)


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
