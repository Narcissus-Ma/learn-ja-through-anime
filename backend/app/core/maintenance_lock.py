"""数据卷目录 inode 上的进程锁，挂载根目录始终保持不变。"""

import fcntl
import os
from contextlib import contextmanager

from app.core.storage import StorageError


@contextmanager
def storage_lock(data_dir, *, exclusive=False):
    if data_dir.is_symlink():
        raise StorageError("数据卷不能是符号链接")
    descriptor = os.open(data_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(
                descriptor,
                (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB,
            )
        except BlockingIOError as exc:
            raise StorageError(
                "数据卷正在使用，请停止 API 和其他运维命令后重试"
            ) from exc
        yield
    finally:
        os.close(descriptor)
