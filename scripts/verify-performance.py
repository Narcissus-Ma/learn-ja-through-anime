# ruff: noqa: E402
"""在隔离合成数据上执行真实 HTTP 性能验收，不读取用户内容。"""

import hashlib
import http.client
import importlib.metadata
import io
import json
import math
import os
import platform
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from alembic import command
from alembic.config import Config
from PIL import Image
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.auth.service import initialize_account
from app.catalog.models import Anime, Scene
from app.core.config import Settings
from app.core.database import create_database_engine
from app.core.storage import resolve_storage
from app.media.models import Media, MediaReference

LOCALES = ("zh-CN", "zh-TW", "en-US", "ja-JP")
SAMPLES = 100
WARMUPS = 10


class HttpResponse:
    def __init__(self, status: int, body: bytes):
        self.status_code = status
        self.body = body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.body.decode()}")

    def json(self) -> dict:
        return json.loads(self.body)


class HttpClient:
    def __init__(self, port: int):
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        self.cookie = ""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.connection.close()

    def request(self, method: str, path: str, headers=None, body=None):
        headers = dict(headers or {})
        if self.cookie:
            headers["Cookie"] = self.cookie
        self.connection.request(method, quote(path, safe="/?=&-"), body, headers)
        response = self.connection.getresponse()
        if cookie := response.getheader("Set-Cookie"):
            self.cookie = cookie.split(";", 1)[0]
        return HttpResponse(response.status, response.read())

    def get(self, path: str):
        return self.request("GET", path)

    def post(self, path: str, *, headers: dict, payload: dict):
        body = json.dumps(payload).encode()
        return self.request(
            "POST", path, {**headers, "Content-Type": "application/json"}, body
        )


def prepare(directory: Path) -> Settings:
    settings = Settings(
        _env_file=None,
        data_dir=directory / "data",
        backup_dir=directory / "backup",
        cookie_secure=False,
    )
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["settings"] = settings
    command.upgrade(config, "head")
    engine = create_database_engine(settings)
    now = datetime.now(UTC)
    layout = resolve_storage(settings.data_dir)
    image_buffer = io.BytesIO()
    Image.new("RGB", (1280, 720), (70, 110, 160)).save(image_buffer, "JPEG")
    image_bytes = image_buffer.getvalue()
    try:
        with Session(engine) as session:
            initialize_account(session, "性能验收", "仅供临时性能验收123456")
            for index in range(50):
                session.add(
                    Anime(
                        id=f"anime-{index:03d}",
                        title={locale: f"合成动漫 {index}" for locale in LOCALES},
                        summary="仅供性能验收的合成内容",
                        tags=["学习"],
                        version=1,
                        created_at=now,
                        updated_at=now,
                    )
                )
            session.flush()
            for index in range(2000):
                identifier = f"scene-{index:04d}"
                media_id = f"image-{index:04d}"
                key = f"{index:032x}"
                (layout.media_dir / key).write_bytes(image_bytes)
                session.add(
                    Media(
                        id=media_id,
                        storage_key=key,
                        original_name=f"合成图片-{index}.jpg",
                        mime_type="image/jpeg",
                        size=len(image_bytes),
                        width=1280,
                        height=720,
                        checksum=hashlib.sha256(image_bytes).hexdigest(),
                        created_at=now,
                        status="ready",
                    )
                )
                # 半数场景包含四语言 Markdown，其余场景验证缺失翻译回退。
                locales = LOCALES if index % 2 == 0 else LOCALES[:1]
                description = {
                    locale: (
                        f"# 场景 {index}\n\n**语法讲解** `こんにちは`\n\n"
                        + "学习例句：今天一起练习日语。\n\n" * 40
                    )
                    for locale in locales
                }
                session.add(
                    Scene(
                        id=identifier,
                        anime_id=f"anime-{index // 40:03d}",
                        title={locale: f"合成场景 {index}" for locale in locales},
                        description=description,
                        tags=["学习", f"分组-{index % 20}"],
                        image_media_id=media_id,
                        image_alt="合成测试图片",
                        episode=str(index % 40 + 1),
                        order=index % 40,
                        version=1,
                        created_at=now,
                        updated_at=now,
                    )
                )
            session.flush()
            session.add_all(
                MediaReference(
                    media_id=f"image-{index:04d}",
                    owner_type="scene",
                    owner_id=f"scene-{index:04d}",
                    field="image",
                )
                for index in range(2000)
            )
            session.commit()
    finally:
        engine.dispose()
    return settings


def physical_memory_bytes() -> int:
    if sys.platform == "darwin":
        return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True))
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")


def rss_bytes(pid: int) -> int:
    status = Path(f"/proc/{pid}/status")
    if status.exists():
        for line in status.read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    result = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True)
    return int(result.strip()) * 1024


def measure(client: HttpClient, path: str, expected: int | None) -> dict:
    elapsed = []
    for index in range(WARMUPS + SAMPLES):
        started = time.perf_counter()
        response = client.get(path)
        duration = (time.perf_counter() - started) * 1000
        response.raise_for_status()
        payload = response.json()
        if expected is not None:
            assert len(payload["items"]) == expected, "返回条目数量不符"
        else:
            assert payload["description"] and payload["id"], "详情内容缺失"
        if index >= WARMUPS:
            elapsed.append(duration)
    return {
        "path": path,
        "samples": SAMPLES,
        "warmups": WARMUPS,
        "p50_ms": round(statistics.median(elapsed), 3),
        "p95_ms": round(sorted(elapsed)[math.ceil(SAMPLES * 0.95) - 1], 3),
        "max_ms": round(max(elapsed), 3),
        "samples_ms": [round(value, 3) for value in elapsed],
    }


def main() -> int:
    report = {
        "created_at": datetime.now(UTC).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": sys.version,
            "cpu_count": os.cpu_count(),
            "resource_limits": {
                "note": "限制读取自 cgroup；本机空值不等同于 2 核 4GB 参考环境",
                **{
                    name: Path(path).read_text().strip()
                    if Path(path).exists()
                    else None
                    for name, path in (
                        ("cpu_max", "/sys/fs/cgroup/cpu.max"),
                        ("memory_max", "/sys/fs/cgroup/memory.max"),
                    )
                },
            },
            "physical_memory_bytes": physical_memory_bytes(),
            "versions": {
                name: importlib.metadata.version(name)
                for name in ("fastapi", "uvicorn", "sqlalchemy", "pillow")
            },
        },
        "dataset": {
            "animes": 50,
            "scenes": 2000,
            "markdown_scenes": 2000,
            "four_locale_scenes": 1000,
            "locales": LOCALES,
            "markdown_paragraphs_per_locale": 40,
            "markdown_characters_per_locale": [
                len(
                    f"# 场景 {index}\n\n**语法讲解** `こんにちは`\n\n"
                    + "学习例句：今天一起练习日语。\n\n" * 40
                )
                for index in (0, 1999)
            ],
            "search_match_count": 2000,
            "search_match_ratio": 1.0,
            "images": 2000,
            "image_dimensions": [1280, 720],
            "image_note": "独立合成纯色 JPEG，不代表真实截图的压缩率",
        },
        "method": "单 Uvicorn 进程，HTTP keep-alive，串行请求，最近秩 p95",
        "passed": False,
        "results": {},
    }
    output = Path(
        os.environ.get(
            "PERFORMANCE_REPORT", str(ROOT / "output" / "t12-performance.json")
        )
    )
    process = None
    try:
        with tempfile.TemporaryDirectory(prefix="learn-ja-performance-") as temporary:
            directory = Path(temporary)
            settings = prepare(directory)
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            env = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("APP_")
            }
            env.update(
                APP_DATA_DIR=str(settings.data_dir),
                APP_BACKUP_DIR=str(settings.backup_dir),
                APP_COOKIE_SECURE="false",
                PYTHONPATH=str(BACKEND),
            )
            with (directory / "server.log").open("w+") as log:
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                        "--no-access-log",
                    ],
                    cwd=directory,
                    env=env,
                    stdout=log,
                    stderr=log,
                )
                try:
                    with HttpClient(port) as client:
                        deadline = time.monotonic() + 30
                        while True:
                            if process.poll() is not None:
                                log.seek(0)
                                raise RuntimeError(log.read())
                            try:
                                if client.get("/health/ready").status_code == 200:
                                    break
                            except (OSError, http.client.HTTPException):
                                client.connection.close()
                            if time.monotonic() > deadline:
                                raise RuntimeError("API 启动超时")
                            time.sleep(0.1)
                        client.post(
                            "/api/v1/auth/login",
                            headers={"Origin": "http://127.0.0.1:5173"},
                            payload={
                                "username": "性能验收",
                                "password": "仅供临时性能验收123456",
                            },
                        ).raise_for_status()
                        report["rss_before_bytes"] = rss_bytes(process.pid)
                        cases = (
                            ("list", "/api/v1/library/animes", 50, 300),
                            (
                                "scene_list",
                                "/api/v1/library/animes/anime-000/scenes",
                                40,
                                300,
                            ),
                            ("detail", "/api/v1/library/scenes/scene-0000", None, 300),
                            ("search", "/api/v1/library/search?q=学习", 2000, 500),
                        )
                        cases += (
                            (
                                "search_empty",
                                "/api/v1/library/search?q=没有匹配的合成词",
                                0,
                                500,
                            ),
                        )
                        for locale in LOCALES:
                            for name, path, expected, threshold in cases:
                                separator = "&" if "?" in path else "?"
                                result = measure(
                                    client,
                                    f"{path}{separator}locale={locale}",
                                    expected,
                                )
                                result.update(
                                    threshold_ms=threshold,
                                    passed=result["p95_ms"] < threshold,
                                )
                                result["rss_after_bytes"] = rss_bytes(process.pid)
                                label = f"{name}_{locale}"
                                report["results"][label] = result
                                print(
                                    f"{label}: p95={result['p95_ms']}ms"
                                    f" / {threshold}ms",
                                    flush=True,
                                )
                        layout = resolve_storage(settings.data_dir)
                        report["disk"] = {
                            "data_bytes": sum(
                                file.stat().st_size
                                for file in layout.generation_dir.rglob("*")
                                if file.is_file()
                            ),
                            "database_bytes": layout.database_path.stat().st_size,
                            "image_bytes": sum(
                                file.stat().st_size
                                for file in layout.media_dir.iterdir()
                            ),
                        }
                        report["rss_after_bytes"] = rss_bytes(process.pid)
                        report["passed"] = all(
                            result["passed"] for result in report["results"].values()
                        )
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
    except Exception as error:  # noqa: BLE001 - 将验收异常写入结果后非零退出
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"验收结果：{output}", flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
