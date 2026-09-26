from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.auth.service import initialize_account
from app.main import create_app


def test_media_lifecycle(settings, migrated_config):
    app = create_app(settings)
    with app.state.session_factory() as session:
        initialize_account(session, "owner", "example-password")
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/media").status_code == 401
        login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"username": "owner", "password": "example-password"},
        )
        headers = {
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": login.json()["csrfToken"],
        }
        for kind, ext, mime in [
            ("PNG", "png", "image/png"),
            ("JPEG", "jpg", "image/jpeg"),
            ("WEBP", "webp", "image/webp"),
        ]:
            image = BytesIO()
            Image.new("RGB", (2, 3)).save(image, kind)
            response = client.post(
                "/api/v1/admin/media",
                headers=headers,
                files={"file": (f"示例.{ext}", image.getvalue(), mime)},
            )
            assert response.status_code == 201, response.text
            media = response.json()
            assert media["width"] == 2 and media["referenceCount"] == 0
            assert client.get(media["url"]).content == image.getvalue()
            assert (
                client.delete(
                    f"/api/v1/admin/media/{media['id']}", headers=headers
                ).status_code
                == 204
            )
