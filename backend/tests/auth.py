import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.errors import ApplicationError
from app.main import create_app


def test_login_requires_origin(settings, migrated_config):
    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "owner", "password": "example-password"},
        )
    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"


def test_account_service_exists():
    from importlib.util import find_spec

    assert find_spec("app.auth") is not None, "认证模块尚未实现"


ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "example-password"


@pytest.fixture
def client(settings, migrated_config):
    from app.auth.service import initialize_account

    application = create_app(settings)
    with application.state.session_factory() as session:
        initialize_account(session, "owner", PASSWORD)
    with TestClient(application) as client:
        yield client


def login(client, **headers):
    return client.post(
        "/api/v1/auth/login",
        json={"username": "owner", "password": PASSWORD},
        headers={**ORIGIN, **headers},
    )


def test_initialize_unique_and_hash(settings, migrated_config):
    from app.auth.models import Account
    from app.auth.service import initialize_account, reset_password

    application = create_app(settings)
    with application.state.session_factory() as session:
        assert session.scalar(select(Account)) is None
        with pytest.raises(ApplicationError) as error:
            reset_password(session, PASSWORD)
        assert error.value.code == "ACCOUNT_NOT_FOUND"
        with pytest.raises(ApplicationError):
            initialize_account(session, " owner", PASSWORD)
        initialize_account(session, "owner", PASSWORD)
        account = session.scalar(select(Account))
        assert account.password_hash.startswith("$argon2id$")
        assert PASSWORD not in account.password_hash
        with pytest.raises(ApplicationError) as error:
            initialize_account(session, "other", PASSWORD)
        assert error.value.code == "ACCOUNT_EXISTS"
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "INSERT INTO accounts "
                    "(id, username, password_hash, credential_version) "
                    "VALUES (2, 'other', 'hash', 1)"
                )
            )
        session.rollback()
        assert session.scalar(select(Account)).username == "owner"


def test_login_session_logout_and_token_storage(client):
    from app.auth.models import AuthSession

    response = login(client)
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    token = client.cookies.get("learn_ja_session")
    with client.app.state.session_factory() as session:
        row = session.scalar(select(AuthSession))
        assert row.token_hash != token and len(row.token_hash) == 64
    assert client.get("/api/v1/auth/session").json() == response.json()
    headers = {**ORIGIN, "X-CSRF-Token": response.json()["csrfToken"]}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/session").status_code == 401


@pytest.mark.parametrize(
    "origin", [None, "null", "https://attacker.test", "http://localhost:5173/"]
)
def test_login_origin_rejected(client, origin):
    headers = {} if origin is None else {"Origin": origin}
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "owner", "password": PASSWORD},
        headers=headers,
    )
    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"


def test_duplicate_origin_and_csrf_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "owner", "password": PASSWORD},
        headers=[("Origin", ORIGIN["Origin"]), ("Origin", ORIGIN["Origin"])],
    )
    assert response.status_code == 403
    login(client)
    assert client.post("/api/v1/auth/logout", headers=ORIGIN).status_code == 403
    assert (
        client.put(
            "/api/v1/auth/password",
            headers={**ORIGIN, "X-CSRF-Token": "wrong"},
            json={"currentPassword": PASSWORD, "newPassword": "new-password-123"},
        ).status_code
        == 403
    )


def test_password_and_reset_revoke_all_sessions(client):
    from app.auth.service import reset_password

    login(client)
    token = client.cookies.get("learn_ja_session")
    second = login(client)
    headers = {**ORIGIN, "X-CSRF-Token": second.json()["csrfToken"]}
    assert (
        client.put(
            "/api/v1/auth/password",
            headers=headers,
            json={"currentPassword": "wrong", "newPassword": "new-password-123"},
        ).status_code
        == 401
    )
    assert (
        client.put(
            "/api/v1/auth/password",
            headers=headers,
            json={"currentPassword": PASSWORD, "newPassword": "new-password-123"},
        ).status_code
        == 204
    )
    assert client.get("/api/v1/auth/session").status_code == 401
    client.cookies.set("learn_ja_session", token)
    assert client.get("/api/v1/auth/session").status_code == 401
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login",
        headers=ORIGIN,
        json={"username": "owner", "password": "new-password-123"},
    )
    assert response.status_code == 200
    with client.app.state.session_factory() as session:
        reset_password(session, PASSWORD)
    assert client.get("/api/v1/auth/session").status_code == 401


def test_rate_limit_ignores_spoofed_forwarded_ip(client):
    for index in range(5):
        response = client.post(
            "/api/v1/auth/login",
            headers={**ORIGIN, "X-Forwarded-For": str(index)},
            json={"username": "owner", "password": "wrong"},
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"
    response = login(client)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert response.headers["cache-control"] == "no-store"


def test_expiry_and_secure_cookie(client):
    from datetime import UTC, datetime, timedelta

    from app.auth.models import AuthSession

    client.app.state.settings.cookie_secure = True
    response = login(client)
    assert "Secure" in response.headers["set-cookie"]
    client.app.state.settings.cookie_secure = False
    login(client)
    with client.app.state.session_factory() as session:
        for row in session.scalars(select(AuthSession)):
            row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert client.get("/api/v1/auth/session").status_code == 401


def test_protected_dependencies_and_unimplemented_routes(client):
    from fastapi import Depends

    from app.auth.dependencies import require_session, require_write

    for path in ["/test/read", "/test/media", "/test/admin"]:
        client.app.add_api_route(
            path, lambda: {"ok": True}, dependencies=[Depends(require_session)]
        )
        assert client.get(path).status_code == 401
    client.app.add_api_route(
        "/test/write",
        lambda: {"ok": True},
        methods=["POST"],
        dependencies=[Depends(require_write)],
    )
    assert client.post("/test/write", headers=ORIGIN).status_code == 401
    assert client.get("/api/v1/anime").status_code == 404


def test_login_cannot_create_session_after_concurrent_reset(client, monkeypatch):
    from app.auth import service

    original = service.verify_password

    def verify_then_reset(encoded, password):
        result = original(encoded, password)
        with client.app.state.session_factory() as session:
            service.reset_password(session, "replacement-password")
        return result

    monkeypatch.setattr(service, "verify_password", verify_then_reset)
    assert login(client).status_code == 401
    from app.auth.models import AuthSession

    with client.app.state.session_factory() as session:
        assert session.scalar(select(AuthSession)) is None


@pytest.mark.parametrize(
    "username,password",
    [
        (" owner", PASSWORD),
        ("owner\n", PASSWORD),
        ("a\x00b", PASSWORD),
        ("owner", "a" * 129),
        ("owner", ""),
    ],
)
def test_login_schema_validation(client, username, password):
    response = client.post(
        "/api/v1/auth/login",
        headers=ORIGIN,
        json={"username": username, "password": password},
    )
    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    assert "input" not in response.json()["error"]


def test_ip_limit_applies_across_usernames(client):
    for index in range(20):
        response = client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": f"unknown-{index}", "password": "wrong"},
        )
        assert response.status_code == 401
    response = login(client)
    assert response.status_code == 429


def test_session_expiry_is_fixed(client):
    first = login(client).json()
    second = client.get("/api/v1/auth/session").json()
    assert first["expiresAt"] == second["expiresAt"]
    from datetime import UTC, datetime

    remaining = datetime.fromisoformat(
        first["expiresAt"].replace("Z", "+00:00")
    ) - datetime.now(UTC)
    assert 604795 < remaining.total_seconds() <= 604800


def test_invalid_reset_preserves_password_and_sessions(client):
    from app.auth.service import reset_password

    login(client)
    with (
        client.app.state.session_factory() as session,
        pytest.raises(ApplicationError),
    ):
        reset_password(session, "short")
    assert client.get("/api/v1/auth/session").status_code == 200
    assert login(client).status_code == 200


def test_concurrent_initialization_preserves_single_account(settings, migrated_config):
    from concurrent.futures import ThreadPoolExecutor

    from app.auth.models import Account
    from app.auth.service import initialize_account

    application = create_app(settings)

    def initialize(username):
        with application.state.session_factory() as session:
            try:
                initialize_account(session, username, PASSWORD)
                return "created"
            except ApplicationError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(initialize, ["one", "two"]))
    assert sorted(outcomes) == ["ACCOUNT_EXISTS", "created"]
    with application.state.session_factory() as session:
        assert len(session.scalars(select(Account)).all()) == 1


def test_password_bounds_and_whitespace_preservation(client):
    response = login(client)
    headers = {**ORIGIN, "X-CSRF-Token": response.json()["csrfToken"]}
    for password in ["a" * 11, "a" * 129]:
        invalid = client.put(
            "/api/v1/auth/password",
            headers=headers,
            json={"currentPassword": PASSWORD, "newPassword": password},
        )
        assert invalid.status_code == 422
    new_password = "  preserved-password  "
    assert (
        client.put(
            "/api/v1/auth/password",
            headers=headers,
            json={"currentPassword": PASSWORD, "newPassword": new_password},
        ).status_code
        == 204
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": "owner", "password": new_password.strip()},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            headers=ORIGIN,
            json={"username": "owner", "password": new_password},
        ).status_code
        == 200
    )


def test_auth_openapi_documents_actual_error_envelopes(settings):
    application = create_app(settings)
    schema = application.openapi()
    expected = {
        ("/api/v1/auth/login", "post"): [401, 403, 422, 429],
        ("/api/v1/auth/session", "get"): [401],
        ("/api/v1/auth/logout", "post"): [401, 403],
        ("/api/v1/auth/password", "put"): [401, 403, 422],
    }
    for (path, method), statuses in expected.items():
        responses = schema["paths"][path][method]["responses"]
        for status in [*statuses, 503]:
            assert str(status) in responses
            assert responses[str(status)]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorResponse"
            }
    limited = schema["paths"]["/api/v1/auth/login"]["post"]["responses"]["429"]
    assert limited["headers"]["Retry-After"]["schema"]["type"] == "integer"


def test_locked_database_returns_retryable_error_without_creating_session(client):
    from sqlalchemy import event

    from app.auth.models import AuthSession

    engine = client.app.state.database_engine

    def short_wait(connection, record):
        connection.execute("PRAGMA busy_timeout=20")

    event.listen(engine, "connect", short_wait)
    try:
        with engine.connect() as blocker:
            blocker.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                response = login(client)
            finally:
                blocker.rollback()
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "DATABASE_BUSY"
        assert response.headers["cache-control"] == "no-store"
        assert "INSERT" not in response.text
        with client.app.state.session_factory() as session:
            assert session.scalar(select(AuthSession)) is None
    finally:
        event.remove(engine, "connect", short_wait)


def test_login_missing_storage_returns_sanitized_unavailable(settings):
    with TestClient(create_app(settings)) as client:
        response = login(client)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "STORAGE_UNAVAILABLE"
    assert str(settings.data_dir) not in response.text
    assert not settings.data_dir.exists()
