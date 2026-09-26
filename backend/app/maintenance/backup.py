"""离线备份和恢复：先校验完整候选代，再原子切换 current。"""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import zipfile
import zlib
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from markdown_it import MarkdownIt

from app.core.maintenance_lock import storage_lock
from app.core.storage import StorageError, resolve_storage
from app.media.references import collect

APP_VERSION = "0.1.0"
MAX_FILES = 100_000
MAX_BYTES = 20 * 1024**3
MAX_MANIFEST = 16 * 1024**2
EXCLUDED = [
    "environment variables",
    ".env",
    "compose.yaml",
    "reverse proxy configuration",
    "TLS certificates",
    "previous generations",
    "previous backups",
]


def schema_version():
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[2] / "migrations")
    )
    return ScriptDirectory.from_config(config).get_current_head()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def files_in(directory):
    result = []
    for path in directory.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
            raise StorageError("媒体包含链接或特殊文件")
        if stat.S_ISREG(mode):
            result.append(path)
    return sorted(result)


def validate_database(database, media):
    with closing(
        sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
    ) as connection:
        connection.row_factory = sqlite3.Row
        if (
            connection.execute("PRAGMA integrity_check").fetchall()[0][0] != "ok"
            or connection.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise StorageError("数据库完整性校验失败")
        versions = [
            row[0]
            for row in connection.execute("SELECT version_num FROM alembic_version")
        ]
        if versions != [schema_version()]:
            raise StorageError("数据库版本不兼容")
        media_rows = {
            row["id"]: row for row in connection.execute("SELECT * FROM media")
        }
        for row in media_rows.values():
            key = row["storage_key"]
            if re.fullmatch(r"[a-f0-9]{32}(?:\.tmp)?", key) is None:
                raise StorageError("素材存储标识无效")
            path = media / key
            if row["status"] == "ready" and (
                not path.is_file()
                or path.is_symlink()
                or path.stat().st_size != row["size"]
                or digest(path) != row["checksum"]
            ):
                raise StorageError("素材缺失或校验不一致")
        expected = set()
        links = set()
        for table, owner in (("animes", "anime"), ("scenes", "scene")):
            for row in connection.execute(f"SELECT * FROM {table}"):
                data = dict(row)
                if "description" in data:
                    data["description"] = (
                        json.loads(data["description"]) if data["description"] else None
                    )
                for identifier, field in collect(data):
                    if (
                        identifier not in media_rows
                        or media_rows[identifier]["status"] != "ready"
                    ):
                        raise StorageError("正文引用了不可用素材")
                    expected.add((identifier, owner, row["id"], field))
                for field in ("cover_url", "image_url", "thumb_url"):
                    if data.get(field):
                        links.add(data[field])
                descriptions = data.get("description")
                for text in (
                    descriptions.values()
                    if isinstance(descriptions, dict)
                    else [descriptions]
                ):
                    tokens = MarkdownIt().parse(text or "")
                    while tokens:
                        token = tokens.pop()
                        tokens.extend(token.children or [])
                        for attribute in ("href", "src"):
                            value = token.attrGet(attribute)
                            if value and value.startswith(("https://", "http://")):
                                links.add(value)
        actual = {
            tuple(row)
            for row in connection.execute(
                "SELECT media_id, owner_type, owner_id, field FROM media_references"
            )
        }
        if expected != actual:
            raise StorageError("素材引用索引与正文不一致")
        return sorted(links)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def create_backup(settings):
    with storage_lock(settings.data_dir, exclusive=True):
        return backup_locked(settings)


def backup_locked(settings):
    layout = resolve_storage(settings.data_dir)
    destination = settings.backup_dir
    if destination.is_symlink() or destination.resolve().is_relative_to(
        settings.data_dir.resolve()
    ):
        raise StorageError("备份目录不能位于数据卷中或使用符号链接")
    destination.mkdir(parents=True, exist_ok=True)
    name = f"backup-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}-{uuid4().hex}.zip"
    with tempfile.TemporaryDirectory(prefix=".backup-", dir=destination) as temporary:
        staging = Path(temporary)
        database = staging / "app.db"
        with (
            closing(
                sqlite3.connect(f"{layout.database_path.as_uri()}?mode=ro", uri=True)
            ) as source,
            closing(sqlite3.connect(database)) as target,
        ):
            source.backup(target)
        originals = files_in(layout.media_dir)
        if (
            len(originals) + 1 > MAX_FILES
            or database.stat().st_size + sum(path.stat().st_size for path in originals)
            > MAX_BYTES
        ):
            raise StorageError("备份超过大小或文件数量限制")
        media_snapshot = staging / "media"
        media_snapshot.mkdir()
        for original in originals:
            copied = media_snapshot / original.relative_to(layout.media_dir)
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, copied, follow_symlinks=False)
        links = validate_database(database, media_snapshot)
        entries = [("app.db", database)] + [
            ("media/" + path.relative_to(media_snapshot).as_posix(), path)
            for path in files_in(media_snapshot)
        ]
        if (
            len(entries) > MAX_FILES
            or sum(path.stat().st_size for _, path in entries) > MAX_BYTES
        ):
            raise StorageError("备份超过大小或文件数量限制")
        manifest = {
            "formatVersion": 1,
            "appVersion": APP_VERSION,
            "databaseVersion": schema_version(),
            "createdAt": datetime.now(UTC).isoformat(),
            "files": [
                {"path": name, "size": path.stat().st_size, "sha256": digest(path)}
                for name, path in entries
            ],
            "externalLinks": links,
            "excluded": EXCLUDED,
        }
        encoded_manifest = json.dumps(manifest, ensure_ascii=False).encode("utf-8")
        if len(encoded_manifest) > MAX_MANIFEST:
            raise StorageError("备份清单过大")
        archive = staging / "archive.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as output:
            output.writestr("manifest.json", encoded_manifest)
            for relative, path in entries:
                output.write(path, relative)
        archive.chmod(0o600)
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(archive, destination / name)
        try:
            sync_directory(destination)
        except BaseException:
            (destination / name).unlink(missing_ok=True)
            raise
    return {
        "name": name,
        "createdAt": manifest["createdAt"],
        "size": (destination / name).stat().st_size,
    }


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise StorageError("备份清单必须为对象")
    if (
        type(manifest.get("formatVersion")) is not int
        or manifest["formatVersion"] != 1
        or manifest.get("appVersion") != APP_VERSION
        or manifest.get("databaseVersion") != schema_version()
    ):
        raise StorageError("备份版本不兼容")
    if not isinstance(manifest.get("createdAt"), str):
        raise StorageError("备份时间无效")
    if datetime.fromisoformat(manifest["createdAt"]).tzinfo is None:
        raise StorageError("备份时间必须含时区")
    files = manifest.get("files")
    if not isinstance(files, list) or not files or len(files) > MAX_FILES:
        raise StorageError("备份文件清单无效")
    for item in files:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or type(item.get("size")) is not int
            or item["size"] < 0
            or not isinstance(item.get("sha256"), str)
            or re.fullmatch(r"[a-f0-9]{64}", item["sha256"]) is None
        ):
            raise StorageError("备份文件属性无效")
    for field in ("externalLinks", "excluded"):
        if not isinstance(manifest.get(field), list) or any(
            not isinstance(item, str) for item in manifest[field]
        ):
            raise StorageError("备份外链或排除清单无效")


def unpack_verified(archive, generation):
    if archive.stat().st_size > MAX_BYTES + MAX_MANIFEST + MAX_FILES * 512:
        raise StorageError("备份包过大")
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        names = [entry.filename for entry in entries]
        if (
            len(entries) > MAX_FILES + 1
            or len(names) != len(set(names))
            or "manifest.json" not in names
        ):
            raise StorageError("备份文件数量或目录无效")
        if (
            sum(
                entry.file_size
                for entry in entries
                if entry.filename != "manifest.json"
            )
            > MAX_BYTES
        ):
            raise StorageError("解压大小超过限制")
        for entry in entries:
            name = entry.filename
            mode = entry.external_attr >> 16
            if (
                entry.orig_filename != name
                or entry.flag_bits & 1
                or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                or str(PurePosixPath(name)) != name
                or "\\" in name
                or name.startswith("/")
                or ".." in PurePosixPath(name).parts
                or (
                    name != "manifest.json"
                    and name != "app.db"
                    and not name.startswith("media/")
                )
                or entry.is_dir()
                or (stat.S_IFMT(mode) not in (0, stat.S_IFREG))
            ):
                raise StorageError("备份路径或文件类型不安全")
        if source.getinfo("manifest.json").file_size > MAX_MANIFEST:
            raise StorageError("备份清单过大")
        manifest = json.loads(source.read("manifest.json"))
        validate_manifest(manifest)
        files = manifest["files"]
        declared = {item["path"]: item for item in files}
        if (
            len(declared) != len(files)
            or set(declared) != set(names) - {"manifest.json"}
            or "app.db" not in declared
        ):
            raise StorageError("备份清单与文件不一致")
        (generation / "media").mkdir()
        for name, item in declared.items():
            if source.getinfo(name).file_size != item["size"]:
                raise StorageError("备份文件大小与清单不一致")
            target = generation / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(name) as incoming, target.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
                outgoing.flush()
                os.fsync(outgoing.fileno())
            if (
                target.stat().st_size != item["size"]
                or digest(target) != item["sha256"]
            ):
                raise StorageError("备份文件校验失败")
        validate_database(generation / "app.db", generation / "media")


def restore_backup(settings, archive, *, replace=False):
    data = settings.data_dir
    if data.is_symlink():
        raise StorageError("数据卷不能是符号链接")
    data.mkdir(parents=True, exist_ok=True)
    with storage_lock(data, exclusive=True):
        occupied = any(data.iterdir())
        if occupied and not replace:
            raise StorageError("目标非空，必须显式使用 --replace")
        if occupied:
            resolve_storage(data)
            backup_locked(settings)
        generations = data / "generations"
        generations.mkdir(exist_ok=True)
        generation = generations / uuid4().hex
        generation.mkdir()
        # 临时指针放在 generations 内，中断不会污染活动卷根目录布局。
        link = generations / f".current-{uuid4().hex}"
        switched = False
        try:
            unpack_verified(archive, generation)
            with closing(sqlite3.connect(generation / "app.db")) as connection:
                connection.execute("PRAGMA journal_mode=DELETE")
                connection.execute("DELETE FROM auth_sessions")
                connection.commit()
            with (generation / "app.db").open("rb") as database:
                os.fsync(database.fileno())
            for directory in sorted((generation / "media").rglob("*"), reverse=True):
                if directory.is_dir():
                    sync_directory(directory)
            sync_directory(generation / "media")
            sync_directory(generation)
            sync_directory(generations)
            link.symlink_to(f"generations/{generation.name}", target_is_directory=True)
            os.replace(link, data / "current")
            switched = True
            sync_directory(data)
            sync_directory(generations)
        except (
            AttributeError,
            ValueError,
            KeyError,
            TypeError,
            zipfile.BadZipFile,
            zlib.error,
            EOFError,
            sqlite3.DatabaseError,
        ) as exc:
            raise StorageError("备份格式或数据库校验失败") from exc
        finally:
            link.unlink(missing_ok=True)
            if not switched:
                shutil.rmtree(generation)
                if not occupied:
                    generations.rmdir()
    return {"status": "restored"}


def latest_backup(settings):
    if not settings.backup_dir.is_dir() or settings.backup_dir.is_symlink():
        return None
    candidates = []
    for path in settings.backup_dir.glob("backup-*.zip"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with zipfile.ZipFile(path) as archive:
                if archive.getinfo("manifest.json").file_size > MAX_MANIFEST:
                    continue
                manifest = json.loads(archive.read("manifest.json"))
                validate_manifest(manifest)
                candidates.append(
                    {
                        "name": path.name,
                        "createdAt": manifest["createdAt"],
                        "size": path.stat().st_size,
                    }
                )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            zipfile.BadZipFile,
            zlib.error,
            EOFError,
        ):
            continue
    return max(
        candidates,
        key=lambda item: datetime.fromisoformat(item["createdAt"]),
        default=None,
    )
