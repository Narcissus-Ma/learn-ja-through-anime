from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_are_local_and_resolve_against_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None)

    assert settings.data_dir == tmp_path / ".local-data"
    assert settings.backup_dir == tmp_path / ".local-backups"
    assert settings.workers == 1
    assert settings.debug is False
    assert settings.cookie_secure is False
    assert settings.allowed_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    assert not settings.data_dir.exists()
    assert not settings.backup_dir.exists()


def test_dotenv_accepts_frontend_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "VITE_IMAGE_BASE_URL=https://示例.invalid\n"
        "APP_DATA_DIR=./data\n"
        "APP_BACKUP_DIR=./backups\n"
        'APP_ALLOWED_ORIGINS=["https://notes.example"]\n',
        encoding="utf-8",
    )
    settings = Settings()

    assert settings.data_dir == tmp_path / "data"
    assert settings.allowed_origins == ["https://notes.example"]


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "null",
        "file:///data",
        "http://localhost/path",
        "http://localhost/",
        "https://user:password@example.com",
        "https://example.com?secret=value",
        "https://example.com#fragment",
        "https://example.com:bad",
        "https://example.com:99999",
        "https://",
        "https://example.com\n",
    ],
)
def test_invalid_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, allowed_origins=[origin])


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("port", 0),
        ("port", 65536),
        ("workers", 2),
        ("session_lifetime_seconds", 0),
        ("upload_max_bytes", 0),
        ("upload_max_pixels", 0),
        ("allowed_origins", []),
    ],
)
def test_invalid_values_are_rejected(name: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{name: value})


def test_data_and_backup_locations_must_differ(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_dir=tmp_path, backup_dir=tmp_path)


def test_repository_example_is_valid() -> None:
    example = Path(__file__).resolve().parents[2] / ".env.example"
    settings = Settings(_env_file=example)
    assert settings.workers == 1
    assert settings.port == 8000
