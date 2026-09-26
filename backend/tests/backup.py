import json
import os
import sqlite3
import stat
import zipfile
import zlib
from contextlib import closing
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.auth.service import initialize_account
from app.core.config import Settings
from app.core.storage import StorageError, resolve_storage
from app.main import create_app
from app.maintenance import backup

ORIGIN = {"Origin": "http://localhost:5173"}


def login(client):
    return client.post(
        "/api/v1/auth/login",
        headers=ORIGIN,
        json={"username": "owner", "password": "example-password"},
    )


@pytest.fixture
def populated(settings, migrated_config):
    app = create_app(settings)
    with app.state.session_factory() as session:
        initialize_account(session, "owner", "example-password")
    with TestClient(app) as client:
        result = login(client)
        cookie = client.cookies.get("learn_ja_session")
        headers = {**ORIGIN, "X-CSRF-Token": result.json()["csrfToken"]}
        image = BytesIO()
        Image.new("RGB", (2, 3)).save(image, "PNG")
        media = client.post(
            "/api/v1/admin/media",
            headers=headers,
            files={"file": ("图片.png", image.getvalue(), "image/png")},
        )
        assert media.status_code == 201, media.text
        identifier = media.json()["id"]
        anime = client.post(
            "/api/v1/admin/animes",
            headers=headers,
            json={"id": "anime", "title": "作品", "coverMediaId": identifier},
        )
        assert anime.status_code == 201, anime.text
        scene = client.post(
            "/api/v1/admin/scenes",
            headers=headers,
            json={
                "id": "scene",
                "animeId": "anime",
                "imageMediaId": identifier,
                "title": "场景",
                "description": {
                    "zh-CN": f"![本地](/media/{identifier}) [外链](https://example.com/cn)",
                    "ja-JP": "![外链](https://example.com/ja.png)",
                    "en-US": "[参考](https://example.com/en)",
                },
            },
        )
        assert scene.status_code == 201, scene.text
    (resolve_storage(settings.data_dir).media_dir / "orphan").write_bytes(b"orphan")
    return cookie, identifier, image.getvalue()


def fresh(settings, tmp_path):
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "restored",
        backup_dir=settings.backup_dir,
    )


def archive_path(settings):
    return settings.backup_dir / backup.create_backup(settings)["name"]


def rewrite(path, tmp_path, *, transform=None, extra=None):
    target = tmp_path / "changed.zip"
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as output:
        for info in source.infolist():
            content = source.read(info)
            if transform:
                content = transform(info.filename, content)
            if content is not None:
                output.writestr(info, content)
        if extra:
            output.writestr(*extra)
    return target


def test_roundtrip_manifest_system_and_sessions(settings, populated, tmp_path):
    cookie, identifier, image = populated
    path = archive_path(settings)
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["formatVersion"] == 1
        assert manifest["appVersion"] == "0.1.0"
        assert manifest["externalLinks"] == [
            "https://example.com/cn",
            "https://example.com/en",
            "https://example.com/ja.png",
        ]
        assert "media/orphan" in archive.namelist()
        assert not any("generations" in name for name in archive.namelist())
    restored = fresh(settings, tmp_path)
    backup.restore_backup(restored, path)
    with TestClient(create_app(restored)) as client:
        client.cookies.set("learn_ja_session", cookie)
        response = client.get("/api/v1/admin/system")
        assert response.status_code == 401
        assert "no-store" in response.headers["cache-control"]
        assert login(client).status_code == 200
        response = client.get("/api/v1/admin/system")
        assert response.status_code == 200
        result = response.json()
        assert result["counts"] == {"animes": 1, "scenes": 1, "media": 1}
        assert result["mediaBytes"] == len(image) + 6
        assert result["lastBackup"]["name"] == path.name
        assert str(tmp_path) not in response.text
        assert "no-store" in response.headers["cache-control"]
        assert client.get(f"/media/{identifier}").content == image


@pytest.mark.parametrize(
    "kind",
    [
        "tamper",
        "missing",
        "version",
        "schema",
        "traversal",
        "absolute",
        "symlink",
        "duplicate",
    ],
)
def test_invalid_packages_preserve_empty_target(
    settings, migrated_config, tmp_path, kind
):
    original = archive_path(settings)
    extra = None

    def transform(name, content):
        if name == "app.db" and kind == "tamper":
            return content + b"bad"
        if name == "app.db" and kind == "missing":
            return None
        if name == "manifest.json" and kind in ("version", "schema"):
            manifest = json.loads(content)
            manifest["appVersion" if kind == "version" else "databaseVersion"] = (
                "future"
            )
            return json.dumps(manifest).encode()
        return content

    if kind == "traversal":
        extra = ("media/../../escape", b"bad")
    if kind == "absolute":
        extra = ("/escape", b"bad")
    if kind == "symlink":
        entry = zipfile.ZipInfo("media/link")
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        extra = (entry, b"../../../escape")
    if kind == "duplicate":
        extra = ("app.db", b"bad")
    changed = rewrite(original, tmp_path, transform=transform, extra=extra)
    restored = fresh(settings, tmp_path)
    with pytest.raises(StorageError):
        backup.restore_backup(restored, changed)
    assert list(restored.data_dir.iterdir()) == []
    assert not (tmp_path / "escape").exists()


def test_replace_preserves_mount_inode_old_generation_and_backup(settings, populated):
    original = archive_path(settings)
    previous = resolve_storage(settings.data_dir)
    inode = settings.data_dir.stat().st_ino
    with pytest.raises(StorageError, match="非空"):
        backup.restore_backup(settings, original)
    backup.restore_backup(settings, original, replace=True)
    assert settings.data_dir.stat().st_ino == inode
    assert resolve_storage(settings.data_dir).generation_dir != previous.generation_dir
    assert previous.database_path.is_file()
    assert len(list(settings.backup_dir.glob("backup-*.zip"))) == 2


def test_switch_failure_preserves_active_generation(settings, populated, monkeypatch):
    original = archive_path(settings)
    previous = os.readlink(settings.data_dir / "current")
    real_replace = os.replace

    def fail_switch(source, target):
        if Path(target).name == "current":
            raise OSError("模拟原子切换失败")
        return real_replace(source, target)

    monkeypatch.setattr(backup.os, "replace", fail_switch)
    with pytest.raises(OSError):
        backup.restore_backup(settings, original, replace=True)
    assert os.readlink(settings.data_dir / "current") == previous
    assert len(list((settings.data_dir / "generations").iterdir())) == 1
    with TestClient(create_app(settings)) as client:
        assert login(client).status_code == 200


def test_backup_interrupted_is_not_successful(settings, migrated_config, monkeypatch):
    def fail(*args):
        raise OSError("模拟磁盘写入失败")

    monkeypatch.setattr(backup.os, "replace", fail)
    with pytest.raises(OSError):
        backup.create_backup(settings)
    assert backup.latest_backup(settings) is None
    assert not list(settings.backup_dir.iterdir())


def test_api_process_lock_blocks_maintenance(settings, migrated_config):
    original = archive_path(settings)
    with TestClient(create_app(settings)):
        with pytest.raises(StorageError, match="停止 API"):
            backup.create_backup(settings)
        with pytest.raises(StorageError, match="停止 API"):
            backup.restore_backup(settings, original, replace=True)


def test_media_and_reference_validation(settings, populated):
    layout = resolve_storage(settings.data_dir)
    identifier = populated[1]
    with sqlite3.connect(layout.database_path) as connection:
        connection.execute("DELETE FROM media_references")
    with pytest.raises(StorageError, match="引用索引"):
        backup.create_backup(settings)
    (layout.media_dir / identifier).unlink()
    with pytest.raises(StorageError, match="素材缺失"):
        backup.create_backup(settings)


def test_symlink_media_and_current_escape_rejected(settings, migrated_config, tmp_path):
    layout = resolve_storage(settings.data_dir)
    (layout.media_dir / "link").symlink_to(tmp_path)
    with pytest.raises(StorageError, match="链接"):
        backup.create_backup(settings)
    (layout.media_dir / "link").unlink()
    current = settings.data_dir / "current"
    current.unlink()
    current.symlink_to(tmp_path)
    with pytest.raises(StorageError, match="链接"):
        backup.create_backup(settings)


def test_limits_before_extract(settings, migrated_config, tmp_path, monkeypatch):
    original = archive_path(settings)
    monkeypatch.setattr(backup, "MAX_BYTES", 1)
    restored = fresh(settings, tmp_path)
    with pytest.raises(StorageError):
        backup.restore_backup(restored, original)
    assert not list(restored.data_dir.iterdir())


def test_hard_exit_after_temporary_symlink_keeps_old_volume_usable(settings, populated):
    import subprocess
    import sys

    original = archive_path(settings)
    previous = os.readlink(settings.data_dir / "current")
    script = """
import os
import sys
from pathlib import Path
from app.core.config import Settings
from app.maintenance.backup import restore_backup
settings = Settings(
    _env_file=None, data_dir=Path(sys.argv[1]), backup_dir=Path(sys.argv[2])
)
original_replace = os.replace
def stop_before_switch(source, target):
    if Path(target).name == "current":
        assert Path(source).is_symlink()
        os._exit(73)
    original_replace(source, target)
os.replace = stop_before_switch
restore_backup(settings, Path(sys.argv[3]), replace=True)
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(settings.data_dir),
            str(settings.backup_dir),
            str(original),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 73, result.stderr
    assert os.readlink(settings.data_dir / "current") == previous
    assert list((settings.data_dir / "generations").glob(".current-*"))
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/ready").status_code == 200
        assert login(client).status_code == 200


def test_missing_volume_at_start_requires_restart(settings, migration_config):
    from alembic import command

    with TestClient(create_app(settings)) as client:
        assert not settings.data_dir.exists()
        command.upgrade(migration_config, "head")
        assert client.get("/health/ready").status_code == 503
        assert login(client).status_code == 503
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/ready").status_code == 200


def test_cli_and_migration_obey_exclusive_maintenance_lock(
    settings, migrated_config, monkeypatch, capsys
):
    from alembic import command

    from app.cli import main
    from app.core.maintenance_lock import storage_lock

    monkeypatch.setenv("APP_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("APP_BACKUP_DIR", str(settings.backup_dir))
    with storage_lock(settings.data_dir, exclusive=True):
        assert main(["init-account", "--username", "owner"]) == 1
        assert "停止 API" in capsys.readouterr().err
        with pytest.raises(StorageError):
            command.upgrade(migrated_config, "head")
    with TestClient(create_app(settings)), pytest.raises(StorageError):
        command.upgrade(migrated_config, "head")


def test_latest_backup_uses_time_not_random_filename(settings, migrated_config):
    first = archive_path(settings)
    second = archive_path(settings)
    assert backup.latest_backup(settings)["name"] == second.name
    assert first != second


def test_system_skips_backup_with_corrupt_manifest_stream(settings, populated):
    valid = archive_path(settings)
    damaged = settings.backup_dir / "backup-corrupt.zip"
    with zipfile.ZipFile(damaged, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", "{}")
    content = bytearray(damaged.read_bytes())
    # 本地文件头长 30 字节；把压缩流块类型改为 DEFLATE 保留值。
    content[30 + len("manifest.json")] = 7
    damaged.write_bytes(content)
    with zipfile.ZipFile(damaged) as archive, pytest.raises(zlib.error):
        archive.read("manifest.json")
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        assert login(client).status_code == 200
        response = client.get("/api/v1/admin/system")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["lastBackup"]["name"] == valid.name
        assert result["counts"] == {"animes": 1, "scenes": 1, "media": 1}


@pytest.mark.parametrize(
    "manifest", [None, [], {"formatVersion": True}, {"formatVersion": 1, "files": None}]
)
def test_malformed_manifests_are_sanitized(
    settings, migrated_config, tmp_path, manifest
):
    original = archive_path(settings)
    altered = rewrite(
        original,
        tmp_path,
        transform=lambda name, content: (
            json.dumps(manifest).encode() if name == "manifest.json" else content
        ),
    )
    restored = fresh(settings, tmp_path)
    with pytest.raises(StorageError):
        backup.restore_backup(restored, altered)
    assert list(restored.data_dir.iterdir()) == []


def test_missing_media_rejected_even_with_matching_manifest(
    settings, populated, tmp_path
):
    original = archive_path(settings)
    missing = f"media/{populated[1]}"

    def transform(name, content):
        if name == missing:
            return None
        if name == "manifest.json":
            manifest = json.loads(content)
            manifest["files"] = [
                item for item in manifest["files"] if item["path"] != missing
            ]
            return json.dumps(manifest).encode()
        return content

    altered = rewrite(original, tmp_path, transform=transform)
    with pytest.raises(StorageError, match="素材缺失"):
        backup.restore_backup(fresh(settings, tmp_path), altered)


def test_backup_directory_sync_failure_does_not_report_success(
    settings, migrated_config, monkeypatch
):
    monkeypatch.setattr(
        backup,
        "sync_directory",
        lambda path: (_ for _ in ()).throw(OSError("模拟同步失败")),
    )
    with pytest.raises(OSError):
        backup.create_backup(settings)
    assert backup.latest_backup(settings) is None


@pytest.mark.parametrize("kind", ["schema", "integrity", "foreign-key", "references"])
def test_database_semantics_checked_after_archive_hashes(
    settings, populated, tmp_path, kind
):
    import hashlib

    original = archive_path(settings)
    altered_db = tmp_path / "altered.db"
    with zipfile.ZipFile(original) as archive:
        altered_db.write_bytes(archive.read("app.db"))
    if kind == "integrity":
        altered_db.write_bytes(b"invalid SQLite database")
    else:
        with closing(sqlite3.connect(altered_db)) as connection:
            connection.execute("PRAGMA journal_mode=DELETE")
            if kind == "schema":
                connection.execute("UPDATE alembic_version SET version_num='unknown'")
            elif kind == "foreign-key":
                connection.execute(
                    "INSERT INTO auth_sessions VALUES ('invalid', 999, '2099-01-01')"
                )
            else:
                connection.execute("DELETE FROM media_references")
            connection.commit()
    payload = altered_db.read_bytes()

    def transform(name, content):
        if name == "app.db":
            return payload
        if name == "manifest.json":
            manifest = json.loads(content)
            for item in manifest["files"]:
                if item["path"] == "app.db":
                    item["size"] = len(payload)
                    item["sha256"] = hashlib.sha256(payload).hexdigest()
            return json.dumps(manifest).encode()
        return content

    altered = rewrite(original, tmp_path, transform=transform)
    previous = os.readlink(settings.data_dir / "current")
    with pytest.raises(StorageError):
        backup.restore_backup(settings, altered, replace=True)
    assert os.readlink(settings.data_dir / "current") == previous


def test_replace_refuses_to_proceed_when_safety_backup_fails(
    settings, migrated_config, monkeypatch
):
    original = archive_path(settings)
    previous = os.readlink(settings.data_dir / "current")

    def fail(settings):
        raise OSError("模拟备份卷没有可用空间")

    monkeypatch.setattr(backup, "backup_locked", fail)
    with pytest.raises(OSError):
        backup.restore_backup(settings, original, replace=True)
    assert os.readlink(settings.data_dir / "current") == previous
    assert len(list((settings.data_dir / "generations").iterdir())) == 1


def test_process_interrupted_backup_is_not_visible(settings, migrated_config):
    import subprocess
    import sys

    script = """
import os
import sys
import zipfile
from pathlib import Path
from app.core.config import Settings
from app.maintenance.backup import create_backup
settings = Settings(
    _env_file=None, data_dir=Path(sys.argv[1]), backup_dir=Path(sys.argv[2])
)
def stop_during_package(*args, **kwargs):
    os._exit(74)
zipfile.ZipFile.write = stop_during_package
create_backup(settings)
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(settings.data_dir),
            str(settings.backup_dir),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 74, result.stderr
    assert list(settings.backup_dir.glob(".backup-*"))
    assert backup.latest_backup(settings) is None
    assert not list(settings.backup_dir.glob("backup-*.zip"))
