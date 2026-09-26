"""独立验证阅读和管理 API 的可观察契约。"""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.auth.service import initialize_account
from app.main import create_app

ORIGIN = {"Origin": "http://localhost:5173"}


@pytest.fixture
def catalog_client(settings, migrated_config):
    app = create_app(settings)
    with app.state.session_factory() as session:
        initialize_account(session, "契约测试账号", "契约测试密码123456")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": "契约测试账号", "password": "契约测试密码123456"},
        )
        assert response.status_code == 200
        client.headers.update({**ORIGIN, "X-CSRF-Token": response.json()["csrfToken"]})
        yield client


def anime(identifier="anime-a", **values):
    return {
        "id": identifier,
        "title": {"zh-CN": "示例动漫", "ja-JP": "アニメ"},
        "coverUrl": "https://example.com/cover.jpg",
        **values,
    }


def scene(identifier="scene-a", **values):
    return {
        "id": identifier,
        "animeId": "anime-a",
        "title": {"zh-CN": "默认标题", "ja-JP": ""},
        "imageUrl": "https://example.com/scene.jpg",
        "description": {"zh-CN": "仅存在正文的关键词", "ja-JP": ""},
        "tags": {"zh-CN": ["语法"], "ja-JP": []},
        **values,
    }


def test_catalog_routes_require_authentication(settings, migrated_config):
    with TestClient(create_app(settings)) as client:
        for method, path in [
            ("GET", "/api/v1/library/animes"),
            ("GET", "/api/v1/library/animes/missing"),
            ("GET", "/api/v1/library/animes/missing/scenes"),
            ("GET", "/api/v1/library/scenes/missing"),
            ("GET", "/api/v1/library/search?q=词语"),
            ("GET", "/api/v1/admin/animes"),
            ("GET", "/api/v1/admin/animes/missing"),
            ("GET", "/api/v1/admin/scenes"),
            ("GET", "/api/v1/admin/scenes/missing"),
            ("POST", "/api/v1/admin/animes"),
            ("POST", "/api/v1/admin/scenes"),
            ("PUT", "/api/v1/admin/animes/missing"),
            ("PUT", "/api/v1/admin/scenes/missing"),
            ("DELETE", "/api/v1/admin/animes/missing"),
            ("DELETE", "/api/v1/admin/scenes/missing"),
        ]:
            result = client.request(method, path)
            assert result.status_code == 401, (method, path, result.text)
            assert result.json()["error"]["code"] == "UNAUTHENTICATED"


def test_localized_empty_values_and_raw_admin_content(catalog_client):
    client = catalog_client
    assert client.post("/api/v1/admin/animes", json=anime()).status_code == 201
    result = client.post("/api/v1/admin/scenes", json=scene())
    assert result.status_code == 201, result.text
    assert result.json()["version"] == 1
    assert result.json()["title"]["ja-JP"] == ""
    detail = client.get("/api/v1/library/scenes/scene-a?locale=ja-JP").json()
    assert detail["title"] == ""
    assert detail["tags"] == []
    assert detail["description"] == ""
    assert detail["prevSceneId"] is None and detail["nextSceneId"] is None
    assert (
        "description"
        not in client.get("/api/v1/library/animes/anime-a/scenes").json()["items"][0]
    )
    assert "description" not in client.get("/api/v1/admin/scenes").json()["items"][0]
    assert (
        client.get("/api/v1/library/search?q=关键词&locale=ja-JP").json()["items"] == []
    )
    assert (
        len(client.get("/api/v1/library/search?q=关键词&locale=en-US").json()["items"])
        == 1
    )


def test_full_replace_version_and_move_scene(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    client.post("/api/v1/admin/animes", json=anime("anime-b"))
    created = client.post("/api/v1/admin/scenes", json=scene()).json()
    payload = {
        "version": 1,
        "animeId": "anime-b",
        "imageUrl": "https://example.com/new.jpg",
    }
    updated = client.put("/api/v1/admin/scenes/scene-a", json=payload)
    assert updated.status_code == 200, updated.text
    value = updated.json()
    assert value["version"] == 2 and value["createdAt"] == created["createdAt"]
    assert value["description"] is None
    for identifier, count in [("anime-a", 0), ("anime-b", 1)]:
        assert (
            client.get(f"/api/v1/library/animes/{identifier}").json()["sceneCount"]
            == count
        )
    conflict = client.put("/api/v1/admin/scenes/scene-a", json=payload)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "VERSION_CONFLICT"
    assert (
        client.delete(
            "/api/v1/admin/scenes/scene-a", headers={"If-Match": '"1"'}
        ).status_code
        == 409
    )
    deleted = client.delete("/api/v1/admin/scenes/scene-a", headers={"If-Match": '"2"'})
    assert deleted.status_code == 204 and deleted.content == b""


def test_two_clients_cannot_overwrite_same_version(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())

    # 两个客户端复用会话，但各自创建独立 HTTP 请求和数据库 Session。
    def save(title):
        with TestClient(client.app) as other:
            other.cookies.update(client.cookies)
            other.headers.update(client.headers)
            return other.put(
                "/api/v1/admin/animes/anime-a",
                json={
                    "version": 1,
                    "title": title,
                    "coverUrl": "https://example.com/cover.jpg",
                },
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(save, ["第一台设备", "第二台设备"]))
    assert sorted(item.status_code for item in results) == [200, 409]
    assert client.get("/api/v1/admin/animes/anime-a").json()["version"] == 2


@pytest.mark.parametrize("query", ["page=0", "pageSize=101", "pageSize=0", "page=abc"])
def test_invalid_pagination_uses_error_envelope(catalog_client, query):
    result = catalog_client.get(f"/api/v1/admin/animes?{query}")
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "VALIDATION_ERROR"


def test_catalog_openapi_uses_camel_case_and_error_schema(settings):
    schema = create_app(settings).openapi()
    operation = schema["paths"]["/api/v1/admin/scenes"]["post"]
    assert "201" in operation["responses"]
    assert operation["responses"]["422"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/ErrorResponse")
    reference = operation["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    properties = schema["components"]["schemas"][reference.rsplit("/", 1)[-1]][
        "properties"
    ]
    assert "animeId" in properties and "imageUrl" in properties
    assert "anime_id" not in properties


def test_upgrade_preserves_existing_account(settings, migration_config):
    from alembic import command

    command.upgrade(migration_config, "initial")
    app = create_app(settings)
    with app.state.session_factory() as session:
        initialize_account(session, "升级前账号", "升级前的密码123456")
    command.upgrade(migration_config, "head")
    # 同时检查 SQLAlchemy metadata 与正式迁移没有结构漂移。
    command.check(migration_config)
    with TestClient(app) as client:
        result = client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": "升级前账号", "password": "升级前的密码123456"},
        )
        assert result.status_code == 200
        assert client.get("/api/v1/library/animes").json() == {"items": []}


@pytest.mark.parametrize("header", [None, "1", '"0"', '"-1"', 'W/"1"', "*", '"1", "2"'])
def test_delete_requires_exact_version_header(catalog_client, header):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    result = client.delete(
        "/api/v1/admin/animes/anime-a",
        headers={} if header is None else {"If-Match": header},
    )
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get("/api/v1/admin/animes/anime-a").status_code == 200


def test_admin_filter_and_page_total_are_consistent(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    for index in range(3):
        client.post(
            "/api/v1/admin/scenes",
            json=scene(f"scene-{index}", tags={"ja-JP": ["検索タグ"]}),
        )
    first = client.get("/api/v1/admin/scenes?q=検索タグ&pageSize=2&page=1").json()
    beyond = client.get("/api/v1/admin/scenes?q=検索タグ&pageSize=2&page=3").json()
    assert first["total"] == beyond["total"] == 3
    assert len(first["items"]) == 2 and beyond["items"] == []
    assert first["pageSize"] == 2 and first["page"] == 1
    assert client.get("/api/v1/admin/scenes?q=仅存在正文").json()["total"] == 0


def test_invalid_updates_leave_version_and_content_unchanged(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    original = client.post("/api/v1/admin/scenes", json=scene()).json()
    invalid = {
        key: value
        for key, value in scene(animeId="does-not-exist").items()
        if key != "id"
    }
    invalid["version"] = 1
    response = client.put("/api/v1/admin/scenes/scene-a", json=invalid)
    assert response.status_code in (404, 422)
    assert client.get("/api/v1/admin/scenes/scene-a").json() == original


def test_content_responses_are_private_and_not_cached(catalog_client):
    response = catalog_client.get("/api/v1/library/animes")
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]


def test_success_openapi_has_typed_read_and_admin_models(settings):
    schema = create_app(settings).openapi()
    for path, method, status in [
        ("/api/v1/library/animes", "get", "200"),
        ("/api/v1/library/search", "get", "200"),
        ("/api/v1/admin/animes", "get", "200"),
        ("/api/v1/admin/scenes", "post", "201"),
    ]:
        response = schema["paths"][path][method]["responses"][status]["content"][
            "application/json"
        ]["schema"]
        assert response.get("$ref") or response.get("properties"), path


def test_episode_supports_fractional_number_and_null_language(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    result = client.post(
        "/api/v1/admin/scenes", json=scene(episode={"ja-JP": None, "zh-CN": 1.5})
    )
    assert result.status_code == 201, result.text
    assert (
        client.get("/api/v1/library/scenes/scene-a?locale=ja-JP").json()["episode"]
        == 1.5
    )


def test_markdown_can_describe_media_path_or_use_external_media_path(catalog_client):
    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    result = client.post(
        "/api/v1/admin/scenes",
        json=scene(
            description="路径说明：/media/ 是素材路由。\n![外部图](https://example.com/media/image.jpg)"
        ),
    )
    assert result.status_code == 201, result.text


@pytest.mark.parametrize(
    "values",
    [
        {"id": "路径/不可用"},
        {"id": "a" * 129},
        {"title": "a" * 201},
        {"title": {"fr-FR": "不支持的语言"}},
        {"title": {"zh-CN": None}},
        {"summary": "a" * 10001},
        {"tags": ["标签"] * 31},
        {"tags": ["a" * 51]},
        {"tags": "不是数组"},
        {"coverUrl": "javascript:alert(1)"},
        {"coverUrl": "https://example.com:invalid/a.jpg"},
        {"coverUrl": None},
        {"coverUrl": "https://example.com/" + "a" * 2048},
        {"coverMediaId": "missing-media"},
        {"updatedAt": "2020-01-01T00:00:00Z"},
    ],
)
def test_anime_input_constraints_do_not_write_data(catalog_client, values):
    result = catalog_client.post("/api/v1/admin/animes", json=anime(**values))
    assert result.status_code == 422, result.text
    assert result.json()["error"]["code"] == "VALIDATION_ERROR"
    assert catalog_client.get("/api/v1/admin/animes").json()["total"] == 0


@pytest.mark.parametrize(
    "values",
    [
        {"order": True},
        {"order": 1.5},
        {"order": 2**31},
        {"imageAlt": "a" * 2001},
        {"description": "a" * 200001},
        {"episode": True},
        {"episode": "a" * 201},
        {"imageUrl": None},
        {"imageMediaId": "missing-media"},
        {"description": "![本地图](/media/missing)"},
    ],
)
def test_scene_input_constraints_do_not_write_data(catalog_client, values):
    catalog_client.post("/api/v1/admin/animes", json=anime())
    result = catalog_client.post("/api/v1/admin/scenes", json=scene(**values))
    assert result.status_code == 422, result.text
    assert catalog_client.get("/api/v1/admin/scenes").json()["total"] == 0


def test_catalog_writes_require_csrf_even_with_valid_session(catalog_client):
    catalog_client.headers.pop("X-CSRF-Token")
    result = catalog_client.post("/api/v1/admin/animes", json=anime())
    assert result.status_code == 403
    assert catalog_client.get("/api/v1/admin/animes").json()["total"] == 0


@pytest.mark.parametrize(
    "markdown",
    [
        "![图](/media&#47;missing)",
        r"![图](/media\/missing)",
        "![图](/%6dedia/missing)",
        "![图][引用]\n\n[引用]: /media&#47;missing",
    ],
)
def test_encoded_local_markdown_images_are_rejected(catalog_client, markdown):
    catalog_client.post("/api/v1/admin/animes", json=anime())
    result = catalog_client.post(
        "/api/v1/admin/scenes", json=scene(description=markdown)
    )
    assert result.status_code == 422, result.text
    assert catalog_client.get("/api/v1/admin/scenes").json()["total"] == 0


@pytest.mark.parametrize(
    "markdown",
    [
        "~~~markdown\n![图](/media/missing)\n~~~",
        "    ![图](/media/missing)",
        "`![图](/media/missing)`",
        "```markdown\n![图](/media/missing)\n```",
    ],
)
def test_code_examples_are_not_treated_as_media_references(catalog_client, markdown):
    catalog_client.post("/api/v1/admin/animes", json=anime())
    result = catalog_client.post(
        "/api/v1/admin/scenes", json=scene(description=markdown)
    )
    assert result.status_code == 201, result.text


def test_detail_reads_consistent_snapshot_during_concurrent_delete(
    catalog_client, monkeypatch
):
    from app.catalog import repository, service
    from app.catalog.models import Scene

    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    client.post("/api/v1/admin/scenes", json=scene())
    original = repository.ordered_scenes
    changed = False

    def delete_between_queries(session, *args, **kwargs):
        nonlocal changed
        if not changed:
            changed = True
            with client.app.state.session_factory() as writer:
                service.delete(writer, Scene, "scene-a", 1)
        return original(session, *args, **kwargs)

    monkeypatch.setattr(repository, "ordered_scenes", delete_between_queries)
    response = client.get("/api/v1/library/scenes/scene-a")
    assert response.status_code == 200, response.text
    assert response.json()["id"] == "scene-a"
    assert response.json()["prevSceneId"] is None
    assert response.json()["nextSceneId"] is None
    assert client.get("/api/v1/library/scenes/scene-a").status_code == 404


def test_search_reads_consistent_snapshot_during_concurrent_insert(
    catalog_client, monkeypatch
):
    from app.catalog import repository, service
    from app.catalog.models import Anime, Scene
    from app.catalog.schemas import AnimeCreate, SceneCreate

    client = catalog_client
    client.post("/api/v1/admin/animes", json=anime())
    client.post("/api/v1/admin/scenes", json=scene())
    original = repository.all_rows
    changed = False

    def insert_between_queries(session, model):
        nonlocal changed
        rows = original(session, model)
        if model is Anime and not changed:
            changed = True
            with client.app.state.session_factory() as writer:
                service.save(writer, Anime, AnimeCreate(**anime("anime-new")))
                service.save(
                    writer,
                    Scene,
                    SceneCreate(**scene("scene-new", animeId="anime-new")),
                )
        return rows

    monkeypatch.setattr(repository, "all_rows", insert_between_queries)
    response = client.get("/api/v1/library/search?q=默认标题")
    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["items"]] == ["scene-a"]
    fresh = client.get("/api/v1/library/search?q=默认标题")
    assert len(fresh.json()["items"]) == 2
