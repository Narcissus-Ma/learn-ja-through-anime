from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_live_reports_alive_without_creating_storage(tmp_path: Path) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    assert (backend_dir / "app/main.py").is_file(), "应用工厂尚未实现"

    from app.core.config import Settings
    from app.main import create_app

    data_dir = tmp_path / "data"
    settings = Settings(_env_file=None, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert not data_dir.exists()


def test_request_id_is_generated_and_never_trusts_client_header(
    settings: Settings,
) -> None:
    with TestClient(create_app(settings)) as client:
        first = client.get("/health/live", headers={"X-Request-ID": "client-spoofed"})
        second = client.get("/health/live")

    first_id = first.headers["X-Request-ID"]
    assert UUID(first_id).version == 4
    assert first_id != second.headers["X-Request-ID"]


def test_readiness_error_uses_response_request_id(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")

    error = response.json()["error"]
    assert error["requestId"] == response.headers["X-Request-ID"]
    assert error["message"] == "服务尚未就绪"


def test_ready_requires_a_real_alembic_head(
    settings: Settings, migration_config: Config
) -> None:
    versions = Path(migration_config.get_main_option("script_location")) / "versions"
    for revision in versions.glob("*.py"):
        revision.unlink()
    command.upgrade(migration_config, "head")
    with TestClient(create_app(settings, migrations_path=versions.parent)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_READY"


def test_ready_accepts_current_revision(
    settings: Settings, migrated_config: Config
) -> None:
    with TestClient(
        create_app(
            settings,
            migrations_path=Path(migrated_config.get_main_option("script_location")),
        )
    ) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_rejects_outdated_revision(
    settings: Settings, migrated_config: Config
) -> None:
    command.revision(migrated_config, message="待升级结构", rev_id="test_next")
    with TestClient(
        create_app(
            settings,
            migrations_path=Path(migrated_config.get_main_option("script_location")),
        )
    ) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_READY"


@pytest.mark.parametrize("target", ["media", "database_directory", "database"])
def test_ready_checks_actual_writability_without_leaking_paths(
    target: str, settings: Settings, migrated_config: Config
) -> None:
    generation = (settings.data_dir / "current").resolve()
    targets = {
        "media": generation / "media",
        "database_directory": generation,
        "database": generation / "app.db",
    }
    path = targets[target]
    original_mode = path.stat().st_mode
    path.chmod(0o555 if path.is_dir() else 0o444)
    try:
        with TestClient(
            create_app(
                settings,
                migrations_path=Path(
                    migrated_config.get_main_option("script_location")
                ),
            )
        ) as client:
            response = client.get("/health/ready")
    finally:
        path.chmod(original_mode)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_READY"
    assert str(settings.data_dir) not in response.text
    assert str(generation) not in response.text


def test_readiness_does_not_recreate_deleted_database(
    settings: Settings, migrated_config: Config
) -> None:
    database_path = settings.data_dir / "current/app.db"
    database_path.unlink()
    with TestClient(
        create_app(
            settings,
            migrations_path=Path(migrated_config.get_main_option("script_location")),
        )
    ) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert not database_path.exists()


def test_ready_without_migrations_is_safe_and_does_not_create_data(
    tmp_path: Path,
) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    assert (backend_dir / "app/main.py").is_file(), "应用工厂尚未实现"

    from app.core.config import Settings
    from app.main import create_app

    data_dir = tmp_path / "private-data"
    settings = Settings(_env_file=None, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_READY"
    assert str(tmp_path) not in response.text
    assert not data_dir.exists()
