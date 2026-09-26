"""只在临时目录准备真实后端，供阅读与认证浏览器测试使用。"""

import os
import signal
import sys
import tempfile
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.auth.service import initialize_account
from app.core.config import Settings
from app.main import create_app
from app.maintenance.importer import import_content, inspect_source


def main():
    def stop(_signal, _frame):
        # Uvicorn 完成优雅关闭后会重发信号，转为正常退出以执行临时目录清理。
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    with tempfile.TemporaryDirectory(prefix="learn-ja-e2e-") as directory:
        root = Path(directory)
        settings = Settings(
            _env_file=None,
            data_dir=root / "data",
            backup_dir=root / "backup",
            allowed_origins=["http://127.0.0.1:4173"],
            cookie_secure=False,
        )
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "migrations"))
        config.attributes["settings"] = settings
        command.upgrade(config, "head")
        app = create_app(settings)
        with Session(app.state.database_engine) as session:
            initialize_account(session, "阅读测试", "仅供本机测试123456")
            import_content(
                session,
                settings,
                inspect_source(ROOT / "e2e" / "fixtures" / "legacy-content"),
            )
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=int(os.environ.get("E2E_API_PORT", "8765")),
            access_log=False,
        )


if __name__ == "__main__":
    main()
