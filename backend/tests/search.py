import pytest
from fastapi.testclient import TestClient

from app.auth.service import initialize_account
from app.main import create_app


@pytest.fixture
def content_client(settings, migrated_config):
    application = create_app(settings)
    with application.state.session_factory() as session:
        initialize_account(session, "owner", "example-password")
    with TestClient(application) as client:
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"username": "owner", "password": "example-password"},
        )
        client.headers.update(
            {
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": response.json()["csrfToken"],
            }
        )
        yield client


def add_anime(client, identifier="a", **values):
    response = client.post(
        "/api/v1/admin/animes",
        json={
            "id": identifier,
            "title": {"zh-CN": "动漫标题", "ja-JP": "作品"},
            "coverUrl": "https://example.com/a.png",
            **values,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_scene(client, identifier="s", **values):
    response = client.post(
        "/api/v1/admin/scenes",
        json={
            "id": identifier,
            "animeId": "a",
            "imageUrl": "https://example.com/s.png",
            **values,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def results(client, query, locale="zh-CN"):
    return client.get(
        "/api/v1/library/search", params={"q": query, "locale": locale}
    ).json()["items"]


def test_search_literal_casefold_locale_and_body(content_client):
    client = content_client
    add_anime(client)
    add_scene(
        client,
        description={"zh-CN": "Straße 100% key_word もう一回", "ja-JP": "日本語限定"},
        title="场景标题",
        tags=["语法"],
    )
    for query in ["  STRASSE  ", "%", "_", "もう一回", "动漫标题", "语法", "场景标题"]:
        assert len(results(client, query)) == 1
    for query in ["", "  ", "keyXword", "strasse", "动漫标题"]:
        assert results(client, query, "ja-JP") == []
    assert "description" not in results(client, "STRASSE")[0]


def test_order_navigation_and_canonical_fallback(content_client):
    client = content_client
    add_anime(client)
    for identifier, order in [("z", None), ("a", 1), ("B", 1), ("b", -1)]:
        add_scene(
            client,
            identifier,
            order=order,
            title={"ja-JP": "日本", "en-US": "English", "zh-TW": "繁體"},
            tags={"ja-JP": ["日文"], "zh-TW": []},
        )
    listing = client.get("/api/v1/library/animes/a/scenes").json()["items"]
    assert [item["id"] for item in listing] == ["b", "B", "a", "z"]
    assert listing[0]["title"] == "繁體"
    assert listing[0]["tags"] == []
    for index, item in enumerate(listing):
        detail = client.get(f"/api/v1/library/scenes/{item['id']}").json()
        assert detail["prevSceneId"] == (listing[index - 1]["id"] if index else None)
        assert detail["nextSceneId"] == (
            listing[index + 1]["id"] if index + 1 < len(listing) else None
        )
    add_anime(client, "other")
    add_scene(client, "single", animeId="other")
    detail = client.get("/api/v1/library/scenes/single").json()
    assert detail["prevSceneId"] is None and detail["nextSceneId"] is None


def test_admin_all_languages_filters_and_summary_scope(content_client):
    client = content_client
    add_anime(client, summary="不匹配简介")
    add_scene(
        client,
        title={"zh-CN": "中文", "ja-JP": "日本限定"},
        tags={"en-US": ["Tag"]},
        description="不匹配正文",
    )
    assert client.get("/api/v1/admin/animes?q=不匹配简介").json()["total"] == 0
    assert client.get("/api/v1/admin/animes?q=作品").json()["total"] == 1
    for query in ["日本限定", "TAG"]:
        result = client.get("/api/v1/admin/scenes", params={"q": query}).json()
        assert result["total"] == 1
        assert "description" not in result["items"][0]
    assert client.get("/api/v1/admin/scenes?q=不匹配正文").json()["total"] == 0


def test_metadata_queries_do_not_load_markdown(content_client):
    from sqlalchemy import event

    client = content_client
    add_anime(client)
    add_scene(client, description="正文" * 10000)
    statements = []

    def capture(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = client.app.state.database_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        for url in ["/api/v1/library/animes/a/scenes", "/api/v1/admin/scenes"]:
            statements.clear()
            assert client.get(url).status_code == 200
            assert all("scenes.description" not in sql for sql in statements)
        statements.clear()
        assert client.get("/api/v1/library/scenes/s").status_code == 200
        assert sum("scenes.description" in sql for sql in statements) == 1
    finally:
        event.remove(engine, "before_cursor_execute", capture)


@pytest.mark.parametrize(
    "changes",
    [
        {"id": "非法"},
        {"id": "x" * 129},
        {"id": "bad\n"},
        {"title": "x" * 201},
        {"title": {"zh-CN": "x" * 201}},
        {"title": {"fr-FR": "错误语言"}},
        {"title": 3},
        {"imageAlt": "x" * 2001},
        {"description": "x" * 200001},
        {"tags": ["x"] * 31},
        {"tags": ["x" * 51]},
        {"tags": [1]},
        {"episode": True},
        {"episode": "x" * 201},
        {"episode": 2**53},
        {"order": True},
        {"order": 1.5},
        {"order": 2**31},
        {"imageUrl": None},
        {"imageUrl": "/media/id"},
        {"imageUrl": "javascript:alert(1)"},
        {"imageUrl": "https://example.com:bad/a"},
        {"imageMediaId": "missing"},
        {"thumbMediaId": "missing"},
        {"description": "![图](/media/missing)"},
        {"description": "![图][本地]\n\n[本地]: /media/missing"},
        {"createdAt": "2026-01-01T00:00:00Z"},
        {"unknown": 1},
    ],
)
def test_scene_validation_and_no_partial_creation(content_client, changes):
    client = content_client
    add_anime(client)
    body = {
        "id": "s",
        "animeId": "a",
        "imageUrl": "https://example.com/s.png",
        **changes,
    }
    response = client.post("/api/v1/admin/scenes", json=body)
    assert response.status_code == 422, response.text
    assert client.get("/api/v1/admin/scenes").json()["total"] == 0


def test_failed_replacement_rolls_back_version_and_fields(content_client):
    client = content_client
    add_anime(client)
    created = add_scene(client, title="原标题", description="原正文")
    response = client.put(
        "/api/v1/admin/scenes/s",
        json={
            "animeId": "missing",
            "imageUrl": "https://example.com/replaced.png",
            "title": "新标题",
            "version": 1,
        },
    )
    assert response.status_code == 404
    assert client.get("/api/v1/admin/scenes/s").json() == created
    assert client.get("/api/v1/admin/animes/a").json()["sceneCount"] == 1


def test_foreign_key_restricts_direct_database_deletion(content_client):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    add_anime(content_client)
    add_scene(content_client)
    with content_client.app.state.session_factory() as session:
        with pytest.raises(IntegrityError):
            session.execute(text("DELETE FROM animes WHERE id = 'a'"))
        session.rollback()
