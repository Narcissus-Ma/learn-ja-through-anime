"""用隔离 Compose 项目验证生产镜像；只操作本次创建的临时目录。"""

import http.cookiejar
import ipaddress
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "learn-ja-t11"
SOURCE = Path(os.environ.get("DOCKER_TEST_SOURCE", ROOT / "content-legacy")).resolve()
BIND_IP = str(ipaddress.IPv4Address(os.environ.get("DOCKER_TEST_BIND_IP", "127.0.0.1")))
PORT = int(os.environ.get("DOCKER_TEST_PORT", "18081"))
if not 1 <= PORT <= 65535:
    raise ValueError("测试端口必须在 1 至 65535 之间")
ORIGIN = f"http://{BIND_IP}:{PORT}"


def main():
    output = ROOT / "output" / "docker-t11"
    output.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix="run-", dir=output))
    data, backups, restored = [
        temporary / name for name in ("data", "backups", "restored")
    ]
    for path in (data, backups, restored):
        path.mkdir()
    secret = temporary / "password"
    secret.write_text("仅供容器验收123456", encoding="utf-8")
    secret.chmod(0o644)  # 仅本次虚构账号，供非 root 容器只读读取。
    environment = {
        **os.environ,
        "DATA_DIR": str(data),
        "BACKUP_DIR": str(backups),
        "LAN_BIND_IP": BIND_IP,
        "WEB_PORT": str(PORT),
        "APP_UID": "10001",
        "APP_GID": "10001",
        "APP_ALLOWED_ORIGINS": json.dumps([ORIGIN]),
        "APP_COOKIE_SECURE": "false",
    }
    compose = ["docker", "compose", "-p", PROJECT, "-f", str(ROOT / "compose.yaml")]

    def command(*arguments, check=True, env=None):
        result = subprocess.run(
            [*compose, *arguments],
            cwd=ROOT,
            env=env or environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if check and result.returncode:
            raise RuntimeError(f"容器命令失败：{arguments[0]}\n{result.stderr[-4000:]}")
        return result

    def cli(*arguments, **kwargs):
        return command("run", "--rm", "--no-deps", "-T", "api", *arguments, **kwargs)

    def report(message):
        print(message, flush=True)

    def client():
        return urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(opener, path, method="GET", body=None, headers=None):
        options = {"Origin": ORIGIN, **(headers or {})}
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            options["Content-Type"] = "application/json"
        req = urllib.request.Request(
            ORIGIN + path, data=body, headers=options, method=method
        )
        try:
            response = opener.open(req, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        return response.status, response.read(), response.headers

    def login(opener):
        status, content, headers = request(
            opener,
            "/api/v1/auth/login",
            "POST",
            {
                "username": "容器验收",
                "password": secret.read_text(encoding="utf-8"),
            },
        )
        assert status == 200, status
        assert "no-store" in headers["Cache-Control"]
        return json.loads(content)["csrfToken"]

    def reading_snapshot(opener):
        result = {}
        for locale in ("zh-CN", "zh-TW", "en-US", "ja-JP"):
            path = f"/api/v1/library/animes?locale={locale}"
            status, content, _ = request(opener, path)
            assert status == 200
            animes = json.loads(content)
            result[path] = animes
            for anime in animes["items"]:
                path = f"/api/v1/library/animes/{anime['id']}/scenes?locale={locale}"
                status, content, _ = request(opener, path)
                assert status == 200
                scenes = json.loads(content)
                result[path] = scenes
                for scene in scenes["items"]:
                    path = f"/api/v1/library/scenes/{scene['id']}?locale={locale}"
                    status, content, _ = request(opener, path)
                    assert status == 200
                    result[path] = json.loads(content)
        return result

    def media_checksums(env=None):
        # 包括未引用文件；数据库恢复会撤销会话，因此不要求数据库逐字节相同。
        script = """import hashlib, json
from pathlib import Path
root = Path('/data/current/media')
print(json.dumps({str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(root.rglob('*')) if p.is_file()}))
"""
        return json.loads(cli("python", "-c", script, env=env).stdout)

    if command("ps", "-aq").stdout.strip():
        secret.unlink(missing_ok=True)
        raise RuntimeError("验收项目已有容器，请先确认其归属并手动清理")

    try:
        # 仅挂载并调整新建的测试目录，不接触用户现有数据。
        command(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--user",
            "0:0",
            "--cap-add",
            "CHOWN",
            "api",
            "python",
            "-c",
            "import os; [os.chown(p,10001,10001) for p in ['/data','/backups']]",
        )
        cli("uv", "run", "alembic", "upgrade", "head")
        command(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "-v",
            f"{secret}:/run/password:ro",
            "api",
            "uv",
            "run",
            "python",
            "-m",
            "app.cli",
            "init-account",
            "--username",
            "容器验收",
            "--password-file",
            "/run/password",
        )
        for dry in (True, False):
            args = [
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "-v",
                f"{SOURCE}:/legacy:ro",
                "api",
                "uv",
                "run",
                "python",
                "-m",
                "app.cli",
                "import-content",
                "--source",
                "/legacy",
            ]
            command(*args, *(["--dry-run"] if dry else []))
        command("up", "-d", "--wait", "--wait-timeout", "90")
        report("通过：非 root 初始化、只读导入及健康启动")
        owner, anonymous = client(), client()
        token = login(owner)
        assert request(anonymous, "/api/v1/admin/system")[0] == 401
        for path in (
            "/data/index.json",
            "/data/scenes/demo-scene-01.md",
            "/.env",
            "/backend/app.db",
        ):
            assert request(anonymous, path)[0] == 404, path
        assert request(anonymous, "/")[0] == 200
        assert request(anonymous, "/health/ready")[0] == 200
        # 真实 PNG 经 multipart 上传，由 Pillow/API 校验。
        import struct
        import zlib

        def chunk(kind, payload):
            return (
                struct.pack("!I", len(payload))
                + kind
                + payload
                + struct.pack("!I", zlib.crc32(kind + payload))
            )

        picture = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack("!2I5B", 2, 2, 8, 2, 0, 0, 0))
            + chunk(
                b"IDAT",
                zlib.compress(b"\0" + b"\xff\0\0" * 2 + b"\0" + b"\xff\0\0" * 2),
            )
            + chunk(b"IEND", b"")
        )
        boundary = "container-test-boundary"
        body = (
            (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="file"; filename="test.png"\r\n'
                "Content-Type: image/png\r\n\r\n"
            ).encode()
            + picture
            + f"\r\n--{boundary}--\r\n".encode()
        )
        status, content, _ = request(
            owner,
            "/api/v1/admin/media",
            "POST",
            body,
            {
                "X-CSRF-Token": token,
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
        )
        assert status == 201, (status, content)
        media_id = json.loads(content)["id"]
        assert request(anonymous, f"/media/{media_id}")[0] == 401
        status, image, _ = request(owner, f"/media/{media_id}")
        assert status == 200 and image == picture
        baseline = json.loads(request(owner, "/api/v1/admin/system")[1])["counts"]
        assert cli("python", "-m", "app.cli", "backup", check=False).returncode != 0
        api_id = command("ps", "-q", "api").stdout.strip()
        web_id = command("ps", "-q", "web").stdout.strip()
        inspection = json.loads(subprocess.check_output(["docker", "inspect", api_id]))[
            0
        ]
        networks = inspection["NetworkSettings"]["Networks"]
        network = next(iter(networks))
        old_address = networks[network]["IPAddress"]
        holder = f"{PROJECT}-address-{temporary.name}"
        command("stop", "api")
        command("rm", "-f", "api")
        try:
            # 占住旧地址，确保本次重建真的改变 API IP，而非偶然复用旧地址。
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "-d",
                    "--name",
                    holder,
                    "--network",
                    network,
                    "--ip",
                    old_address,
                    "--entrypoint",
                    "sleep",
                    "nginx:1.28.0-alpine3.21",
                    "120",
                ],
                check=True,
                capture_output=True,
            )
            command("up", "-d", "--no-deps", "--wait", "--wait-timeout", "90", "api")
            new_id = command("ps", "-q", "api").stdout.strip()
            info = json.loads(subprocess.check_output(["docker", "inspect", new_id]))[0]
            assert (
                info["NetworkSettings"]["Networks"][network]["IPAddress"] != old_address
            )
            assert command("ps", "-q", "web").stdout.strip() == web_id
        finally:
            subprocess.run(
                ["docker", "rm", "-f", holder], check=False, capture_output=True
            )
        for _ in range(12):
            status, content, _ = request(owner, f"/media/{media_id}")
            if status == 200 and content == picture:
                break
            time.sleep(0.5)
        else:
            raise AssertionError("API 地址变化后反代未在限定时间内恢复")
        assert (
            json.loads(request(owner, "/api/v1/admin/system")[1])["counts"] == baseline
        )
        report("通过：反代鉴权、静态源拒绝、上传读取、维护互斥、容器重建持久化")
        original_reading = reading_snapshot(owner)
        command("stop", "api")
        original_media = media_checksums()
        archive = json.loads(
            cli("uv", "run", "python", "-m", "app.cli", "backup").stdout
        )["name"]
        before = cli(
            "python",
            "-c",
            "import os; print(os.stat('/data').st_ino, os.readlink('/data/current'))",
        ).stdout.strip()
        script = """import os
from pathlib import Path
from app.core.config import Settings
from app.maintenance.backup import restore_backup
original = os.replace
def interrupt(source, target):
    if Path(target).name == 'current':
        os._exit(73)
    original(source, target)
os.replace = interrupt
restore_backup(Settings(), Path('/backups/ARCHIVE'), replace=True)
""".replace("ARCHIVE", archive)
        interrupted = cli("python", "-c", script, check=False)
        assert interrupted.returncode == 73, interrupted.stderr
        after = cli(
            "python",
            "-c",
            "import os; print(os.stat('/data').st_ino, os.readlink('/data/current'))",
        ).stdout.strip()
        assert before == after
        command("up", "-d", "--wait", "--wait-timeout", "90")
        assert request(owner, f"/media/{media_id}")[1] == picture
        command("stop", "api")
        cli(
            "python",
            "-m",
            "app.cli",
            "restore",
            "--archive",
            f"/backups/{archive}",
            "--replace",
        )
        current = cli(
            "python",
            "-c",
            "import os; print(os.stat('/data').st_ino, os.readlink('/data/current'))",
        ).stdout.strip()
        assert before.split()[0] == current.split()[0] and before != current
        report("通过：真实 bind mount 恢复切换、根 inode 不变、切换前硬退出旧库可用")
        fresh_environment = {**environment, "DATA_DIR": str(restored)}
        command(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--user",
            "0:0",
            "--cap-add",
            "CHOWN",
            "api",
            "python",
            "-c",
            "import os; os.chown('/data',10001,10001)",
            env=fresh_environment,
        )
        command(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "api",
            "python",
            "-m",
            "app.cli",
            "restore",
            "--archive",
            f"/backups/{archive}",
            env=fresh_environment,
        )
        assert media_checksums(fresh_environment) == original_media
        command(
            "up",
            "-d",
            "--force-recreate",
            "--wait",
            "--wait-timeout",
            "90",
            env=fresh_environment,
        )
        assert request(owner, "/api/v1/auth/session")[0] == 401
        login(owner)
        assert (
            json.loads(request(owner, "/api/v1/admin/system")[1])["counts"] == baseline
        )
        assert request(owner, f"/media/{media_id}")[1] == picture
        assert reading_snapshot(owner) == original_reading
        report(
            "通过：全新卷恢复、旧会话失效、四语言正文一致、所有媒体逐文件 SHA-256 一致"
        )
        report("T11 容器演练通过；第二台物理 LAN 设备仍需现场验证。")
    finally:
        command("down", "--remove-orphans", check=False)
        secret.unlink(missing_ok=True)
        report(f"测试容器已清理，测试数据与备份保留于 {temporary}")


if __name__ == "__main__":
    main()
