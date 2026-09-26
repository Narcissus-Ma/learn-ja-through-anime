import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_migration_initializes_empty_volume_and_is_idempotent(
    settings: Settings, migration_config: Config
) -> None:
    command.upgrade(migration_config, "head")
    current = settings.data_dir / "current"
    target = Path(os.readlink(current))

    assert not target.is_absolute()
    assert target.parts[0] == "generations"
    assert len(target.parts) == 2
    assert (current / "app.db").is_file()
    assert (current / "media").is_dir()
    assert not settings.backup_dir.exists()

    command.upgrade(migration_config, "head")
    assert Path(os.readlink(current)) == target
    assert len(list((settings.data_dir / "generations").iterdir())) == 1


def test_migration_refuses_nonempty_unknown_volume_without_overwriting(
    settings: Settings, migration_config: Config
) -> None:
    from app.core.storage import StorageError

    settings.data_dir.mkdir()
    marker = settings.data_dir / "keep.txt"
    marker.write_text("保留现有数据", encoding="utf-8")

    with pytest.raises(StorageError):
        command.upgrade(migration_config, "head")

    assert marker.read_text(encoding="utf-8") == "保留现有数据"
    assert not (settings.data_dir / "current").exists()


@pytest.mark.parametrize(
    "target",
    ["absolute", "../outside", "generations/../outside", "generations/missing"],
)
def test_migration_and_readiness_reject_unsafe_current_link(
    target: str, settings: Settings, migration_config: Config, tmp_path: Path
) -> None:
    from app.core.storage import StorageError

    outside = tmp_path / "outside"
    outside.mkdir()
    marker = outside / "keep.txt"
    marker.write_text("外部数据不能改写", encoding="utf-8")
    settings.data_dir.mkdir()
    (settings.data_dir / "generations").mkdir()
    link_target = str(outside) if target == "absolute" else target
    (settings.data_dir / "current").symlink_to(link_target, target_is_directory=True)

    with pytest.raises(StorageError):
        command.upgrade(migration_config, "head")
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert marker.read_text(encoding="utf-8") == "外部数据不能改写"
    assert list(outside.iterdir()) == [marker]


@pytest.mark.parametrize("entry", ["media", "app.db", "app.db-wal"])
def test_migration_and_readiness_reject_symlinked_active_files(
    entry: str, settings: Settings, migrated_config: Config, tmp_path: Path
) -> None:
    from app.core.storage import StorageError

    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside if entry == "media" else outside / "untouched.db"
    if entry != "media":
        target.write_bytes("外部文件".encode())
    active_entry = settings.data_dir / "current" / entry
    if active_entry.exists():
        active_entry.rmdir() if active_entry.is_dir() else active_entry.unlink()
    active_entry.symlink_to(target, target_is_directory=entry == "media")

    with pytest.raises(StorageError):
        command.upgrade(migrated_config, "head")
    with TestClient(
        create_app(
            settings,
            migrations_path=Path(migrated_config.get_main_option("script_location")),
        )
    ) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    if entry != "media":
        assert target.read_bytes() == "外部文件".encode()


def test_migration_refuses_generation_directory_symlink(
    settings: Settings, migration_config: Config, tmp_path: Path
) -> None:
    from app.core.storage import StorageError

    outside = tmp_path / "outside"
    outside.mkdir()
    (settings.data_dir / "generations").mkdir(parents=True)
    (settings.data_dir / "generations/escaped").symlink_to(outside)
    (settings.data_dir / "current").symlink_to("generations/escaped")

    with pytest.raises(StorageError):
        command.upgrade(migration_config, "head")
    assert list(outside.iterdir()) == []
