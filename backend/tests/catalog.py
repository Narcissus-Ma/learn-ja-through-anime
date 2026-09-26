from fastapi.testclient import TestClient

from app.auth.service import initialize_account
from app.main import create_app


def test_catalog_crud(settings, migrated_config):
    app = create_app(settings)
    with app.state.session_factory() as session:
        initialize_account(session, "owner", "example-password")
    with TestClient(app) as client:
        assert client.get("/api/v1/library/animes").status_code == 401
        login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"username": "owner", "password": "example-password"},
        )
        headers = {
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": login.json()["csrfToken"],
        }
        body = {"id": "demo", "title": "示例", "coverUrl": "https://example.com/a.png"}
        created = client.post("/api/v1/admin/animes", headers=headers, json=body)
        assert created.status_code == 201
        assert created.json()["version"] == 1
        assert (
            client.get("/api/v1/library/animes").json()["items"][0]["title"] == "示例"
        )
        assert (
            client.post("/api/v1/admin/animes", headers=headers, json=body).status_code
            == 409
        )
        assert (
            client.delete(
                "/api/v1/admin/animes/demo", headers={**headers, "If-Match": '"1"'}
            ).status_code
            == 204
        )
