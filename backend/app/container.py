"""容器默认启动先迁移；显式运维命令直接执行并使用各自的数据卷锁。"""

import os
import subprocess
import sys


def main() -> None:
    arguments = sys.argv[1:]
    if arguments == ["serve"]:
        # 迁移失败立即退出，禁止对未就绪数据库启动业务服务。
        subprocess.run(["alembic", "upgrade", "head"], check=True)
        arguments = [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--workers",
            "1",
            "--no-proxy-headers",
        ]
    if not arguments:
        raise SystemExit("请指定 serve 或运维命令")
    os.execvp(arguments[0], arguments)


if __name__ == "__main__":
    main()
