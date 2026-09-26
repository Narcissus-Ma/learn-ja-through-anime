import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_validator

from app.core.config import Settings
from app.main import create_app


class PasswordInput(BaseModel):
    password: str

    @field_validator("password")
    @classmethod
    def reject_password(cls, value: str) -> str:
        raise ValueError(f"不应回显密码：{value}")


def test_validation_error_redacts_input_and_exception_context(
    settings: Settings,
) -> None:
    application = create_app(settings)

    @application.post("/test-validation")
    def validate_password(body: PasswordInput) -> dict[str, str]:
        return {"password": body.password}

    with TestClient(application) as client:
        response = client.post(
            "/test-validation", json={"password": "秘密-DO-NOT-ECHO"}
        )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["fields"] == [{"field": "body.password", "message": "输入格式不正确"}]
    assert error["requestId"] == response.headers["X-Request-ID"]
    assert "DO-NOT-ECHO" not in response.text
    assert "input" not in response.text
    assert "ctx" not in response.text


def test_unhandled_exception_is_generic_even_when_debug_enabled(
    settings: Settings,
) -> None:
    application = create_app(settings.model_copy(update={"debug": True}))

    @application.get("/test-error")
    def fail() -> None:
        raise RuntimeError("秘密路径 /private/data/app.db")

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/test-error")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert response.json()["error"]["requestId"] == response.headers["X-Request-ID"]
    assert "秘密路径" not in response.text
    assert "/private/data" not in response.text


def test_standard_http_errors_share_the_envelope(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        missing = client.get("/does-not-exist")
        method = client.post("/health/live")

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"
    assert method.status_code == 405
    assert method.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert "GET" in method.headers["Allow"]


def test_unstructured_http_exception_does_not_leak_details(settings: Settings) -> None:
    application = create_app(settings)

    @application.get("/test-http-error")
    def fail() -> None:
        raise HTTPException(status_code=503, detail="数据库位于 /private/data/app.db")

    with TestClient(application) as client:
        response = client.get("/test-http-error")

    assert response.json()["error"]["code"] == "HTTP_ERROR"
    assert "/private/data" not in response.text


def test_api_documentation_is_opt_in(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404

    with TestClient(create_app(settings.model_copy(update={"debug": True}))) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_unexpected_error_is_not_reraised_to_server_logs(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    application = create_app(settings)

    @application.get("/test-private-error")
    def fail() -> None:
        raise RuntimeError("不应进入服务器日志的密码")

    # 默认开启异常传播；本测试同时防止 Uvicorn 接到原异常后记录敏感内容。
    with TestClient(application) as client:
        response = client.get("/test-private-error")

    assert response.status_code == 500
    assert "不应进入服务器日志的密码" not in caplog.text
    assert response.json()["error"]["requestId"] in caplog.text


def test_application_error_preserves_retry_after(settings: Settings) -> None:
    from app.core.errors import ApplicationError

    application = create_app(settings)

    @application.get("/test-rate-limit")
    def fail() -> None:
        raise ApplicationError(
            429, "RATE_LIMITED", "请稍后重试", headers={"Retry-After": "300"}
        )

    with TestClient(application) as client:
        response = client.get("/test-rate-limit")
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "300"
    assert response.json()["error"]["code"] == "RATE_LIMITED"
