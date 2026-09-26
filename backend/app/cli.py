"""个人账号运维入口，密码仅来自隐藏交互输入或 secret 文件。"""

import argparse
import getpass
import json
import os
import stat
import sys
from collections.abc import Sequence
from contextlib import ExitStack
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_database_engine
from app.core.errors import ApplicationError
from app.core.maintenance_lock import storage_lock
from app.core.storage import StorageError
from app.health import verify_readiness


class CliError(Exception):
    """只携带适合终端显示的错误消息。"""


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # argparse 默认回显未知参数，可能把误用 --password 传入的密码写进日志。
        self.exit(
            2,
            "命令参数不正确，请使用 --help 查看说明；"
            "密码请用隐藏输入或 --password-file。\n",
        )


def create_parser() -> argparse.ArgumentParser:
    parser = SafeArgumentParser(description="个人学习网站账号管理", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("init-account", "首次创建唯一的个人账号"),
        ("reset-password", "重置个人账号密码并撤销全部会话"),
    ):
        command = commands.add_parser(name, help=description, allow_abbrev=False)
        if name == "init-account":
            command.add_argument("--username", help="请输入用户名；省略时交互输入")
        command.add_argument(
            "--password-file",
            type=Path,
            help="读取 UTF-8 单行密码文件，适用于容器 secret",
        )
    command = commands.add_parser("import-content", help="导入旧内容目录")
    command.add_argument("--source", type=Path, required=True)
    command.add_argument("--dry-run", action="store_true")
    command.add_argument("--image-base-url")
    commands.add_parser("backup", help="停止 API 后创建完整备份")
    command = commands.add_parser("restore", help="停止 API 后校验并恢复备份")
    command.add_argument("--archive", type=Path, required=True)
    command.add_argument("--replace", action="store_true")
    return parser


def read_secret(path: Path) -> str:
    try:
        # 非阻塞打开防止误传 FIFO 导致命令一直等待；secret 可使用系统挂载的链接。
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as secret:
            if not stat.S_ISREG(os.fstat(secret.fileno()).st_mode):
                raise CliError("密码文件必须是普通文件")
            content = secret.read(1025)
        if len(content) > 1024:
            raise CliError("密码文件过大")
        password = content.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise CliError("无法读取 UTF-8 密码文件，请检查文件与权限") from exc
    # 仅移除文件最后一个换行，保留密码中的空格。
    if password.endswith("\r\n"):
        password = password[:-2]
    elif password.endswith("\n"):
        password = password[:-1]
    if "\n" in password or "\r" in password:
        raise CliError("密码文件只能包含一行密码")
    return password


def read_password(path: Path | None) -> str:
    if path is not None:
        return read_secret(path)
    if not sys.stdin.isatty():
        raise CliError("非交互运行必须通过 --password-file 指定密码文件")
    password = getpass.getpass("请输入密码：")
    if password != getpass.getpass("请再次输入密码："):
        raise CliError("两次输入的密码不一致")
    return password


def run_import(arguments):
    from app.maintenance.importer import import_content, inspect_source

    plan = inspect_source(arguments.source, image_base_url=arguments.image_base_url)
    report = plan.report()
    if arguments.dry_run or plan.errors:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(bool(plan.errors))
    settings = Settings()
    engine = create_database_engine(settings)
    try:
        verify_readiness(
            settings, engine, Path(__file__).resolve().parents[1] / "migrations"
        )
        with Session(engine) as session:
            report["status"] = import_content(session, settings, plan)
    finally:
        engine.dispose()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = create_parser().parse_args(argv)
    try:
        with ExitStack() as locks:
            if arguments.command not in {"backup", "restore"}:
                configuration = Settings()
                if configuration.data_dir.exists():
                    locks.enter_context(storage_lock(configuration.data_dir))
            if arguments.command in {"backup", "restore"}:
                from app.maintenance.backup import create_backup, restore_backup

                settings = Settings()
                result = (
                    create_backup(settings)
                    if arguments.command == "backup"
                    else restore_backup(
                        settings, arguments.archive, replace=arguments.replace
                    )
                )
                print(json.dumps(result, ensure_ascii=False))
                return 0
            if arguments.command == "import-content":
                return run_import(arguments)
            password = read_password(arguments.password_file)
            # 延迟导入，--help 不加载账号模型或访问数据库。
            from app.auth.schemas import AccountInput, PasswordResetInput
            from app.auth.service import initialize_account, reset_password

            username = getattr(arguments, "username", None)
            if arguments.command == "init-account":
                if username is None:
                    if not sys.stdin.isatty():
                        raise CliError("非交互初始化必须通过 --username 指定用户名")
                    username = input("请输入用户名：")
                values = AccountInput(username=username, password=password)
                username, password = values.username, values.password
            else:
                values = PasswordResetInput(newPassword=password)
                password = values.new_password

            settings = Settings()
            engine = create_database_engine(settings)
            try:
                verify_readiness(
                    settings, engine, Path(__file__).resolve().parents[1] / "migrations"
                )
                with Session(engine) as session:
                    if arguments.command == "init-account":
                        initialize_account(session, username, password)
                    else:
                        reset_password(session, password)
            finally:
                engine.dispose()
            print(
                "个人账号已创建"
                if arguments.command == "init-account"
                else "密码已重置，全部会话已撤销"
            )
            return 0
    except (EOFError, KeyboardInterrupt):
        print("操作已取消，账号未修改", file=sys.stderr)
        return 1
    except (CliError, ApplicationError, StorageError) as exc:
        print(str(exc), file=sys.stderr)
    except ValidationError:
        print(
            "输入或配置不符合要求：用户名为 1–64 字符且无首尾空白，"
            "新密码为 12–128 字符；请检查配置。",
            file=sys.stderr,
        )
    except (SQLAlchemyError, OSError):
        print(
            "存储不可用，请先执行 alembic upgrade head，并检查目录权限与服务状态。",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
