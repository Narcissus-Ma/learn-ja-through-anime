"""容器入口迁移失败必须阻止服务启动，维护命令不能隐式改库。"""

import subprocess

import pytest

from app import container


def test_serve_migrates_before_single_worker_exec(monkeypatch):
    calls = []
    monkeypatch.setattr(container.sys, "argv", ["入口", "serve"])
    monkeypatch.setattr(
        container.subprocess, "run", lambda *a, **k: calls.append((a, k))
    )
    monkeypatch.setattr(container.os, "execvp", lambda *a: calls.append(a))
    container.main()
    assert calls[0] == ((["alembic", "upgrade", "head"],), {"check": True})
    executable, arguments = calls[1]
    assert executable == "uvicorn"
    assert arguments[arguments.index("--workers") + 1] == "1"
    assert "--reload" not in arguments
    assert "--no-proxy-headers" in arguments


def test_failed_migration_does_not_start_api(monkeypatch):
    monkeypatch.setattr(container.sys, "argv", ["入口", "serve"])

    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "alembic")

    monkeypatch.setattr(container.subprocess, "run", fail)
    monkeypatch.setattr(
        container.os, "execvp", lambda *a: pytest.fail("迁移失败仍启动服务")
    )
    with pytest.raises(subprocess.CalledProcessError):
        container.main()


def test_maintenance_exec_has_no_implicit_migration(monkeypatch):
    command = [
        "uv",
        "run",
        "python",
        "-m",
        "app.cli",
        "restore",
        "--archive",
        "/backups/备份.zip",
    ]
    monkeypatch.setattr(container.sys, "argv", ["入口", *command])
    monkeypatch.setattr(
        container.subprocess, "run", lambda *a, **k: pytest.fail("恢复前不应迁移")
    )
    calls = []
    monkeypatch.setattr(container.os, "execvp", lambda *a: calls.append(a))
    container.main()
    assert calls == [("uv", command)]
