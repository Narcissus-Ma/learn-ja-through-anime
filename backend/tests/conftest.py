import os
import shutil
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in os.environ:
        if name.startswith("APP_"):
            monkeypatch.delenv(name)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        backup_dir=tmp_path / "backups",
    )


@pytest.fixture
def migration_config(tmp_path: Path, settings: Settings) -> Config:
    source = BACKEND_DIR / "migrations"
    assert source.is_dir(), "Alembic 迁移环境尚未实现"
    destination = tmp_path / "migrations"
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(destination))
    config.attributes["settings"] = settings
    return config


@pytest.fixture
def migrated_config(migration_config: Config) -> Config:
    command.upgrade(migration_config, "head")
    return migration_config
