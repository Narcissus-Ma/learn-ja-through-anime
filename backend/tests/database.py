from typing import Annotated

from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.main import create_app


def test_database_connections_enable_required_pragmas(
    settings: Settings, migrated_config: Config
) -> None:
    from app.core.database import Base, create_database_engine

    engine = create_database_engine(settings)
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
            assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000
        assert set(Base.metadata.tables) == {
            "accounts",
            "auth_sessions",
            "animes",
            "scenes",
            "media",
            "media_references",
            "import_manifests",
        }
    finally:
        engine.dispose()


def test_request_sessions_rollback_failures_close_and_require_explicit_commit(
    settings: Settings, migrated_config: Config
) -> None:
    from app.core.database import get_session

    application = create_app(settings)
    engine = application.state.database_engine
    closed: list[Session] = []
    rolled_back: list[Session] = []

    class TrackingSession(Session):
        def close(self) -> None:
            closed.append(self)
            super().close()

        def rollback(self) -> None:
            rolled_back.append(self)
            super().rollback()

    application.state.session_factory = sessionmaker(
        bind=engine, class_=TrackingSession
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE session_probe (id INTEGER PRIMARY KEY)"
        )

    @application.post("/test-transaction")
    def fail(session: Annotated[Session, Depends(get_session)]) -> None:
        session.execute(text("INSERT INTO session_probe (id) VALUES (1)"))
        raise RuntimeError("测试失败回滚")

    @application.post("/test-no-commit")
    def no_commit(session: Annotated[Session, Depends(get_session)]) -> None:
        session.execute(text("INSERT INTO session_probe (id) VALUES (2)"))

    @application.post("/test-commit")
    def commit(session: Annotated[Session, Depends(get_session)]) -> None:
        with session.begin():
            session.execute(text("INSERT INTO session_probe (id) VALUES (3)"))

    with TestClient(application, raise_server_exceptions=False) as client:
        assert client.post("/test-transaction").status_code == 500
        assert client.post("/test-no-commit").status_code == 200
        assert client.post("/test-commit").status_code == 200

    assert len(closed) == 3
    assert len(rolled_back) == 1
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT id FROM session_probe")
        ).scalars().all() == [3]
