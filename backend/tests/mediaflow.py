"""通过公开 API 验证图片持久化、引用及失败恢复。"""

import hashlib
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.auth.service import initialize_account
from app.main import create_app

ORIGIN = {"Origin": "http://localhost:5173"}


def picture(format="PNG", size=(4, 3)):
    stream = io.BytesIO()
    Image.new("RGB", size, color=(24, 80, 160)).save(stream, format=format)
    return stream.getvalue()


@pytest.fixture
def media_client(settings, migrated_config):
    application = create_app(settings)
    with application.state.session_factory() as session:
        initialize_account(session, "素材账号", "素材测试密码123456")
    with TestClient(application) as client:
        result = client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": "素材账号", "password": "素材测试密码123456"},
        )
        assert result.status_code == 200
        client.headers.update({**ORIGIN, "X-CSRF-Token": result.json()["csrfToken"]})
        yield client


def upload(client, content=None, name="截图.png", mime="image/png"):
    return client.post(
        "/api/v1/admin/media",
        files={"file": (name, picture() if content is None else content, mime)},
    )


def uploaded(client):
    result = upload(client)
    assert result.status_code == 201, result.text
    return result.json()


def test_media_routes_require_session_before_parsing_upload(settings, migrated_config):
    with TestClient(create_app(settings)) as client:
        for method, path in [
            ("POST", "/api/v1/admin/media"),
            ("GET", "/api/v1/admin/media"),
            ("GET", "/media/missing"),
            ("DELETE", "/api/v1/admin/media/missing"),
        ]:
            result = client.request(method, path)
            assert result.status_code == 401, result.text
            assert result.json()["error"]["code"] == "UNAUTHENTICATED"


def test_uploaded_image_metadata_stream_and_persistence(media_client):
    client = media_client
    content = picture()
    result = upload(client, content)
    assert result.status_code == 201, result.text
    media = result.json()
    assert media["width"] == 4 and media["height"] == 3
    assert media["size"] == len(content)
    assert media["checksum"] == hashlib.sha256(content).hexdigest()
    assert media["mimeType"] == "image/png"
    assert media["url"] == f"/media/{media['id']}"
    assert media["referenceCount"] == 0 and media["references"] == []
    assert "storageKey" not in media
    response = client.get(media["url"])
    assert response.status_code == 200 and response.content == content
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "private" in response.headers["cache-control"]
    assert "no-store" in response.headers["cache-control"]
    # 应用重建后仍从同一持久卷读取，Cookie 对应服务端会话保持有效。
    with TestClient(create_app(client.app.state.settings)) as restarted:
        restarted.cookies.update(client.cookies)
        assert restarted.get(media["url"]).content == content
    assert client.get("/api/v1/admin/media?unused=true").json()["total"] == 1


def test_cover_scene_and_all_language_markdown_references(media_client):
    client = media_client
    media = uploaded(client)
    identifier = media["id"]
    created = client.post(
        "/api/v1/admin/animes",
        json={"id": "anime", "title": "动漫", "coverMediaId": identifier},
    )
    assert created.status_code == 201, created.text
    assert created.json()["coverUrl"] is None
    assert client.get("/api/v1/library/animes/anime").json()["coverUrl"] == media["url"]
    scene = {
        "id": "scene",
        "animeId": "anime",
        "imageMediaId": identifier,
        "thumbMediaId": identifier,
        "description": {
            "zh-CN": f"![图]({media['url']})\n![重复]({media['url']})",
            "ja-JP": f"![参照][画像]\n\n[画像]: {media['url']}",
        },
    }
    result = client.post("/api/v1/admin/scenes", json=scene)
    assert result.status_code == 201, result.text
    reading = client.get("/api/v1/library/scenes/scene").json()
    assert reading["imageUrl"] == reading["thumbUrl"] == media["url"]
    value = client.get("/api/v1/admin/media").json()["items"][0]
    assert value["referenceCount"] == 5
    assert len(value["references"]) == 5
    assert client.get("/api/v1/admin/media?unused=true").json()["total"] == 0
    deletion = client.delete(f"/api/v1/admin/media/{identifier}")
    assert deletion.status_code == 409
    assert deletion.json()["error"]["code"] == "RESOURCE_IN_USE"
    assert "scene" in deletion.text and "anime" in deletion.text
    assert (
        client.delete(
            "/api/v1/admin/scenes/scene", headers={"If-Match": '"1"'}
        ).status_code
        == 204
    )
    assert (
        client.delete(
            "/api/v1/admin/animes/anime", headers={"If-Match": '"1"'}
        ).status_code
        == 204
    )
    assert (
        client.get("/api/v1/admin/media?unused=true").json()["items"][0][
            "referenceCount"
        ]
        == 0
    )
    assert client.delete(f"/api/v1/admin/media/{identifier}").status_code == 204
    assert client.get(media["url"]).status_code == 404


def test_replacing_image_and_clearing_markdown_releases_old_references(media_client):
    client = media_client
    first, second = uploaded(client), uploaded(client)
    client.post(
        "/api/v1/admin/animes",
        json={"id": "a", "title": "动漫", "coverUrl": "https://example.com/cover.png"},
    )
    client.post(
        "/api/v1/admin/scenes",
        json={
            "id": "s",
            "animeId": "a",
            "imageMediaId": first["id"],
            "description": f"![图]({first['url']})",
        },
    )
    updated = client.put(
        "/api/v1/admin/scenes/s",
        json={"version": 1, "animeId": "a", "imageMediaId": second["id"]},
    )
    assert updated.status_code == 200, updated.text
    assert client.delete(f"/api/v1/admin/media/{first['id']}").status_code == 204
    assert client.delete(f"/api/v1/admin/media/{second['id']}").status_code == 409
    invalid = client.put(
        "/api/v1/admin/scenes/s",
        json={"version": 2, "animeId": "a", "imageMediaId": first["id"]},
    )
    assert invalid.status_code == 422
    assert client.get("/api/v1/admin/scenes/s").json()["version"] == 2
    assert client.get(second["url"]).status_code == 200


def test_delete_failure_is_diagnostic_and_retryable(media_client, monkeypatch):
    from pathlib import Path

    client = media_client
    media = uploaded(client)
    original = Path.unlink
    directory = client.app.state.settings.data_dir / "current/media"
    target = next(directory.iterdir()).resolve()

    def fail(path, *args, **kwargs):
        if path.resolve() == target:
            raise PermissionError("不应输出的内部路径")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail)
    failed = client.delete(f"/api/v1/admin/media/{media['id']}")
    assert failed.status_code == 503
    assert "内部路径" not in failed.text
    remaining = client.get("/api/v1/admin/media").json()["items"][0]
    assert remaining["status"] == "deleting"
    assert client.get(media["url"]).status_code in (404, 503)
    referenced = client.post(
        "/api/v1/admin/animes", json={"title": "不可引用", "coverMediaId": media["id"]}
    )
    assert referenced.status_code == 422
    monkeypatch.setattr(Path, "unlink", original)
    assert client.delete(f"/api/v1/admin/media/{media['id']}").status_code == 204
    assert client.get("/api/v1/admin/media").json()["total"] == 0


@pytest.mark.parametrize(
    "content,name,mime,status",
    [
        (b"<svg></svg>", "图片.svg", "image/svg+xml", 415),
        ("不是图片".encode(), "图片.png", "image/png", 422),
        (picture("JPEG"), "伪装.png", "image/png", 415),
        (picture(), "图片.png", "image/jpeg", 415),
    ],
)
def test_invalid_uploads_do_not_leave_media(media_client, content, name, mime, status):
    result = upload(media_client, content, name, mime)
    assert result.status_code == status, result.text
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0
    directory = media_client.app.state.settings.data_dir / "current/media"
    assert list(directory.iterdir()) == []


def test_file_size_and_pixel_limits(media_client):
    settings = media_client.app.state.settings
    settings.upload_max_bytes = 32
    assert upload(media_client).status_code == 413
    settings.upload_max_bytes = 10 * 1024 * 1024
    settings.upload_max_pixels = 11
    assert upload(media_client).status_code == 413
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0


def test_upload_requires_csrf(media_client):
    media_client.headers.pop("X-CSRF-Token")
    assert upload(media_client).status_code == 403
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0


def test_media_openapi_documents_upload_and_stream(settings):
    schema = create_app(settings).openapi()
    operation = schema["paths"]["/api/v1/admin/media"]["post"]
    assert "multipart/form-data" in operation["requestBody"]["content"]
    assert operation["responses"]["201"]["content"]["application/json"]["schema"].get(
        "$ref"
    )
    for status in [401, 403, 413, 415, 422, 503]:
        assert operation["responses"][str(status)]["content"]["application/json"][
            "schema"
        ]["$ref"].endswith("ErrorResponse")
    response = schema["paths"]["/media/{identifier}"]["get"]["responses"]["200"]
    assert "image/png" in response["content"]


@pytest.mark.parametrize("suffix", ["", ".tmp"])
def test_upload_collision_never_removes_existing_file(
    media_client, monkeypatch, suffix
):
    from types import SimpleNamespace

    from app.media import service

    key = "a" * 32
    directory = media_client.app.state.settings.data_dir / "current/media"
    existing = directory / (key + suffix)
    existing.write_bytes("必须保留".encode())
    monkeypatch.setattr(service, "uuid4", lambda: SimpleNamespace(hex=key))
    result = upload(media_client)
    assert result.status_code == 503
    assert existing.read_bytes() == "必须保留".encode()
    assert list(directory.iterdir()) == [existing]
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0


def test_publish_io_failure_removes_temporary_file(media_client, monkeypatch):
    import os

    def fail(*args, **kwargs):
        raise OSError("不应暴露的磁盘路径")

    monkeypatch.setattr(os, "link", fail)
    result = upload(media_client)
    assert result.status_code == 503
    assert "磁盘路径" not in result.text
    assert (
        list((media_client.app.state.settings.data_dir / "current/media").iterdir())
        == []
    )


def test_upload_database_failure_removes_published_file(media_client, monkeypatch):
    from sqlalchemy.orm import Session

    def fail(session):
        raise RuntimeError("模拟提交失败")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail)
        result = upload(media_client)
    assert result.status_code == 500
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0
    assert (
        list((media_client.app.state.settings.data_dir / "current/media").iterdir())
        == []
    )


def test_delete_recovers_after_file_removed_but_final_commit_fails(
    media_client, monkeypatch
):
    from sqlalchemy.orm import Session

    media = uploaded(media_client)
    original = Session.commit
    calls = 0

    def fail_second(session):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("模拟元数据删除失败")
        return original(session)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail_second)
        result = media_client.delete(f"/api/v1/admin/media/{media['id']}")
    assert result.status_code == 500
    assert (
        media_client.get("/api/v1/admin/media").json()["items"][0]["status"]
        == "deleting"
    )
    assert (
        list((media_client.app.state.settings.data_dir / "current/media").iterdir())
        == []
    )
    assert media_client.delete(f"/api/v1/admin/media/{media['id']}").status_code == 204


def test_symbolic_media_file_cannot_escape_storage(media_client, tmp_path):
    from app.media.models import Media

    media = uploaded(media_client)
    with media_client.app.state.session_factory() as session:
        key = session.get(Media, media["id"]).storage_key
    path = media_client.app.state.settings.data_dir / "current/media" / key
    outside = tmp_path / "private.txt"
    outside.write_bytes(b"private-content")
    path.unlink()
    path.symlink_to(outside)
    result = media_client.get(media["url"])
    assert result.status_code == 503
    assert b"private-content" not in result.content
    assert media_client.delete(f"/api/v1/admin/media/{media['id']}").status_code == 503
    assert outside.read_bytes() == b"private-content"


def test_concurrent_reference_and_delete_never_dangle(media_client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    client = media_client
    media = uploaded(client)
    barrier = Barrier(2)

    def operation(action):
        with TestClient(client.app) as other:
            other.cookies.update(client.cookies)
            other.headers.update(client.headers)
            barrier.wait(timeout=5)
            if action == "save":
                return other.post(
                    "/api/v1/admin/animes",
                    json={
                        "id": "race",
                        "title": "并发引用",
                        "coverMediaId": media["id"],
                    },
                )
            return other.delete(f"/api/v1/admin/media/{media['id']}")

    with ThreadPoolExecutor(max_workers=2) as executor:
        saved, deleted = list(executor.map(operation, ["save", "delete"]))
    assert (saved.status_code, deleted.status_code) in {(201, 409), (422, 204)}
    if saved.status_code == 201:
        assert client.get(media["url"]).status_code == 200
        assert (
            client.get("/api/v1/admin/media").json()["items"][0]["referenceCount"] == 1
        )
    else:
        assert client.get("/api/v1/admin/animes").json()["total"] == 0
        assert client.get("/api/v1/admin/media").json()["total"] == 0


def test_reference_failure_rolls_back_content_and_old_reference(media_client):
    client = media_client
    media = uploaded(client)
    body = {"id": "a", "title": "原始标题", "coverMediaId": media["id"]}
    original = client.post("/api/v1/admin/animes", json=body).json()
    result = client.put(
        "/api/v1/admin/animes/a",
        json={"version": 1, "title": "失败的修改", "coverMediaId": "does-not-exist"},
    )
    assert result.status_code == 422
    assert client.get("/api/v1/admin/animes/a").json() == original
    assert client.delete(f"/api/v1/admin/media/{media['id']}").status_code == 409


@pytest.mark.parametrize(
    "files",
    [
        [("wrong", ("图片.png", picture(), "image/png"))],
        [
            ("file", ("图片.png", picture(), "image/png")),
            ("file", ("图片.png", picture(), "image/png")),
        ],
    ],
)
def test_multipart_requires_exactly_one_file(media_client, files):
    result = media_client.post("/api/v1/admin/media", files=files)
    assert result.status_code == 422
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0


def test_total_multipart_limit_and_missing_content_type(media_client):
    result = media_client.post("/api/v1/admin/media")
    assert result.status_code == 415
    media_client.app.state.settings.upload_max_bytes = 32
    result = upload(media_client, b"x" * 70000)
    assert result.status_code == 413
    assert media_client.get("/api/v1/admin/media").json()["total"] == 0


def test_plain_media_errors_are_not_cached(media_client):
    response = media_client.get("/media/does-not-exist")
    assert response.status_code == 404
    assert "no-store" in response.headers["cache-control"]


def test_truncated_multipart_closes_unfinished_file(media_client, monkeypatch):
    import starlette.formparsers as parsers

    handles = []
    original = parsers.SpooledTemporaryFile

    def tracked(*args, **kwargs):
        handle = original(*args, **kwargs)
        handles.append(handle)
        return handle

    monkeypatch.setattr(parsers, "SpooledTemporaryFile", tracked)
    body = (
        b'--test\r\nContent-Disposition: form-data; name="file"; filename="a.png"\r\n'
        b"Content-Type: image/png\r\n\r\n" + picture()
    )
    response = media_client.post(
        "/api/v1/admin/media",
        content=body,
        headers={"Content-Type": "multipart/form-data; boundary=test"},
    )
    assert response.status_code == 422
    assert handles and all(handle.closed for handle in handles)


def test_corrupt_storage_key_cannot_escape_media_directory(media_client, tmp_path):
    from app.media.models import Media

    media = uploaded(media_client)
    outside = tmp_path / "不可访问.png"
    outside.write_bytes("外部数据".encode())
    with media_client.app.state.session_factory() as session:
        row = session.get(Media, media["id"])
        row.storage_key = str(outside)
        session.commit()
    response = media_client.get(media["url"])
    assert response.status_code == 503
    assert "外部数据" not in response.text
    assert media_client.delete(f"/api/v1/admin/media/{media['id']}").status_code == 503
    assert outside.read_bytes() == "外部数据".encode()
