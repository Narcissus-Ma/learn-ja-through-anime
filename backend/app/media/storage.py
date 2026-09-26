import os
import re
import stat

from app.core.storage import StorageError, resolve_storage


def path(settings, key):
    if re.fullmatch(r"[a-f0-9]{32}(?:\.tmp)?", key) is None:
        raise StorageError("素材存储标识无效")
    return resolve_storage(settings.data_dir).media_dir / key


def open_file(settings, key):
    try:
        descriptor = os.open(
            path(settings, key), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        )
    except OSError as exc:
        raise StorageError("素材文件不可用") from exc
    if not stat.S_ISREG(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise StorageError("素材文件不可用")
    return os.fdopen(descriptor, "rb")


def unlink(settings, key):
    target = path(settings, key)
    if target.is_symlink():
        raise StorageError("素材文件不可用")
    try:
        target.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise StorageError("素材文件删除失败，请重试") from exc
    sync_directory(settings)


def sync_directory(settings):
    """同步发布与删除的目录项，再提交对应数据库元数据。"""
    directory = resolve_storage(settings.data_dir).media_dir
    try:
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError as exc:
        raise StorageError("素材目录同步失败") from exc
