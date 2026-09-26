"""账号命令行入口验证，所有数据均写入 pytest 临时目录。"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

PASSWORD = "测试初始密码-123456"
NEW_PASSWORD = "测试重置密码-654321"
ORIGIN = "http://localhost:5173"


def run_cli(settings: Settings, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("APP_")
    }
    environment.update(
        APP_DATA_DIR=str(settings.data_dir), APP_BACKUP_DIR=str(settings.backup_dir)
    )
    return subprocess.run(
        [sys.executable, "-m", "app.cli", *arguments],
        input="",
        capture_output=True,
        text=True,
        env=environment,
        timeout=20,
    )


def test_cli_help_is_available_without_storage(settings: Settings) -> None:
    result = run_cli(settings, "--help")
    assert result.returncode == 0, result.stderr
    assert "init-account" in result.stdout
    assert "reset-password" in result.stdout
    assert not settings.data_dir.exists()


def test_cli_rejects_password_argument_without_echo(settings: Settings) -> None:
    result = run_cli(settings, "init-account", "--password", PASSWORD)
    assert result.returncode != 0
    assert PASSWORD not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_cli_requires_explicit_secret_for_noninteractive_input(
    settings: Settings,
) -> None:
    result = run_cli(settings, "init-account", "--username", "个人账号")
    assert result.returncode != 0
    assert "--password-file" in result.stderr
    assert not settings.data_dir.exists()


def test_secret_file_initialization_and_reset_revoke_sessions(
    settings: Settings,
    migration_config: Config,
    tmp_path: Path,
) -> None:
    command.upgrade(migration_config, "head")
    secret = tmp_path / "password.txt"
    secret.write_text(PASSWORD + "\n", encoding="utf-8")
    result = run_cli(
        settings,
        "init-account",
        "--username",
        "个人账号",
        "--password-file",
        str(secret),
    )
    assert result.returncode == 0, result.stderr
    repeated = run_cli(
        settings,
        "init-account",
        "--username",
        "另一个账号",
        "--password-file",
        str(secret),
    )
    assert repeated.returncode != 0
    with TestClient(create_app(settings)) as client:
        login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"username": "个人账号", "password": PASSWORD},
        )
        assert login.status_code == 200
        old_cookie = client.cookies.get("learn_ja_session")
        secret.write_text(NEW_PASSWORD, encoding="utf-8")
        reset = run_cli(settings, "reset-password", "--password-file", str(secret))
        assert reset.returncode == 0, reset.stderr
        assert client.get("/api/v1/auth/session").status_code == 401
        old_login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"username": "个人账号", "password": PASSWORD},
        )
        assert old_login.status_code == 401
        new_login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"username": "个人账号", "password": NEW_PASSWORD},
        )
        assert new_login.status_code == 200
        assert old_cookie != client.cookies.get("learn_ja_session")
    for item in (result, repeated, reset):
        assert PASSWORD not in item.stdout + item.stderr
        assert NEW_PASSWORD not in item.stdout + item.stderr
        assert "Traceback" not in item.stderr


@pytest.mark.parametrize(
    "content", ["", "短密码", "a" * 1025, "第一行密码123456\n第二行密码123456"]
)
def test_invalid_secret_does_not_initialize_storage(
    settings: Settings,
    tmp_path: Path,
    content: str,
) -> None:
    secret = tmp_path / "invalid.txt"
    secret.write_text(content, encoding="utf-8")
    result = run_cli(
        settings,
        "init-account",
        "--username",
        "个人账号",
        "--password-file",
        str(secret),
    )
    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert not settings.data_dir.exists()


def test_cli_missing_file_is_sanitized(settings: Settings, tmp_path: Path) -> None:
    path = tmp_path / "不存在的密钥.txt"
    result = run_cli(settings, "reset-password", "--password-file", str(path))
    assert result.returncode != 0
    assert str(path) not in result.stderr
    assert "Traceback" not in result.stderr


def test_interactive_initialization_and_confirmation(
    settings: Settings,
    migration_config: Config,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import cli

    command.upgrade(migration_config, "head")
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "交互账号")
    passwords = iter([PASSWORD, "不一致的密码-123456", PASSWORD, PASSWORD])
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(passwords))
    assert cli.main(["init-account"]) == 1
    assert cli.main(["init-account"]) == 0
    with TestClient(create_app(settings)) as client:
        assert (
            client.post(
                "/api/v1/auth/login",
                headers={"Origin": ORIGIN},
                json={"username": "交互账号", "password": PASSWORD},
            ).status_code
            == 200
        )
    captured = capsys.readouterr()
    assert PASSWORD not in captured.out + captured.err
    assert "两次输入的密码不一致" in captured.err


def test_secret_file_preserves_password_spaces(tmp_path: Path) -> None:
    from app.cli import read_secret

    secret = tmp_path / "spaces.txt"
    secret.write_bytes(b"  password with spaces  \r\n")
    assert read_secret(secret) == "  password with spaces  "


def test_secret_file_rejects_fifo_without_waiting(tmp_path: Path) -> None:
    from app.cli import CliError, read_secret

    path = tmp_path / "fifo"
    os.mkfifo(path)
    with pytest.raises(CliError, match="普通文件"):
        read_secret(path)
