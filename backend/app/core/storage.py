import os
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


class StorageError(RuntimeError):
    """存储不可用，错误信息不包含真实文件路径。"""


@dataclass(frozen=True)
class StorageLayout:
    generation_dir: Path
    database_path: Path
    media_dir: Path


def resolve_storage(data_dir: Path) -> StorageLayout:
    """验证活动布局；只读取现有路径，不创建目录或数据库。"""
    if data_dir.is_symlink() or not data_dir.is_dir():
        raise StorageError("数据卷尚未初始化或布局无效")
    if {entry.name for entry in data_dir.iterdir()} != {"current", "generations"}:
        raise StorageError("数据卷包含未知布局")
    generations = data_dir / "generations"
    current = data_dir / "current"
    if generations.is_symlink() or not generations.is_dir() or not current.is_symlink():
        raise StorageError("活动目录必须使用受控链接")

    target = os.readlink(current)
    if re.fullmatch(r"generations/[A-Za-z0-9][A-Za-z0-9_-]{0,127}", target) is None:
        raise StorageError("活动目录链接不合法")
    generation = data_dir / target
    if generation.is_symlink() or not generation.is_dir():
        raise StorageError("活动数据代不存在或不是普通目录")
    database_path = generation / "app.db"
    media_dir = generation / "media"
    if media_dir.is_symlink() or not media_dir.is_dir():
        raise StorageError("媒体目录不存在或不是普通目录")
    if database_path.is_symlink() or not database_path.is_file():
        raise StorageError("数据库不存在或不是普通文件")
    for suffix in ("-wal", "-shm", "-journal"):
        if (generation / f"app.db{suffix}").is_symlink():
            raise StorageError("数据库附属文件不能是符号链接")
    return StorageLayout(generation, database_path, media_dir)


def initialize_storage(data_dir: Path) -> StorageLayout:
    """仅供迁移调用：初始化空卷，已有布局必须完整且合法。"""
    if data_dir.is_symlink():
        raise StorageError("数据卷不能是符号链接")
    data_dir.mkdir(parents=True, exist_ok=True)
    if any(data_dir.iterdir()):
        return resolve_storage(data_dir)

    generation_id = uuid4().hex
    generations = data_dir / "generations"
    generations.mkdir()
    generation = generations / generation_id
    generation.mkdir()
    (generation / "media").mkdir()
    (generation / "app.db").touch(exist_ok=False)
    (data_dir / "current").symlink_to(
        f"generations/{generation_id}", target_is_directory=True
    )
    return resolve_storage(data_dir)


def verify_directory_writable(directory: Path) -> None:
    """通过创建、写入及同步临时文件检测权限和磁盘状态。"""
    probe = directory / f".readiness-{uuid4().hex}"
    descriptor = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.write(descriptor, b"1")
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
        probe.unlink()


def verify_database_writable(database_path: Path) -> None:
    """WAL 写锁不代表数据库文件本身可写，单独检查且不修改内容。"""
    descriptor = os.open(database_path, os.O_RDWR | os.O_NOFOLLOW)
    os.close(descriptor)
