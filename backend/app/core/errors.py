import logging
import sqlite3
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.storage import StorageError

logger = logging.getLogger(__name__)


class FieldError(BaseModel):
    field: str
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: list[FieldError] | None = None
    request_id: str = Field(serialization_alias="requestId")


class ErrorResponse(BaseModel):
    error: ErrorDetail


class ApplicationError(Exception):
    """只接收可安全展示给客户端的业务错误信息。"""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        fields: list[FieldError] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.fields = fields
        self.headers = headers


class RequestIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id

        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            response = await handle_unexpected_error(Request(scope), exc)
            if response_started:
                # 已发送响应头时只能终止响应，不向服务器传播原始敏感信息。
                raise RuntimeError("响应开始后发生内部错误") from None
            await response(scope, receive, send_with_request_id)


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    fields: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = request.state.request_id
    payload = ErrorResponse(
        error=ErrorDetail(
            code=code, message=message, fields=fields, request_id=request_id
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(by_alias=True, exclude_none=True),
        headers={**(headers or {}), "X-Request-ID": request_id},
    )


async def handle_application_error(
    request: Request, exc: ApplicationError
) -> JSONResponse:
    return error_response(
        request, exc.status_code, exc.code, exc.message, exc.fields, headers=exc.headers
    )


async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # 不回显 input、ctx 或校验器原始消息，避免包含密码和其他提交内容。
    fields = [
        FieldError(
            field=".".join(str(part) for part in item["loc"]),
            message="输入格式不正确",
        )
        for item in exc.errors()
    ]
    return error_response(request, 422, "VALIDATION_ERROR", "请求参数不正确", fields)


async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    messages = {
        404: ("NOT_FOUND", "请求的资源不存在"),
        405: ("METHOD_NOT_ALLOWED", "不支持此请求方法"),
    }
    code, message = messages.get(exc.status_code, ("HTTP_ERROR", "请求无法完成"))
    return error_response(request, exc.status_code, code, message, headers=exc.headers)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "请求处理失败 request_id=%s exception_type=%s",
        request.state.request_id,
        type(exc).__name__,
    )
    return error_response(request, 500, "INTERNAL_ERROR", "服务器内部错误")


async def handle_storage_error(request: Request, exc: StorageError) -> JSONResponse:
    return error_response(request, 503, "STORAGE_UNAVAILABLE", "存储暂不可用")


async def handle_database_error(
    request: Request, exc: OperationalError
) -> JSONResponse:
    # 使用 SQLite 数字错误码，不根据可能带敏感信息的 SQL 或错误文本猜测。
    code = getattr(exc.orig, "sqlite_errorcode", None)
    if isinstance(code, int) and code & 0xFF in {
        sqlite3.SQLITE_BUSY,
        sqlite3.SQLITE_LOCKED,
    }:
        return error_response(request, 503, "DATABASE_BUSY", "数据库忙，请稍后重试")
    return await handle_unexpected_error(request, exc)


def register_error_handlers(application: FastAPI) -> None:
    application.add_exception_handler(StorageError, handle_storage_error)
    application.add_exception_handler(OperationalError, handle_database_error)
    application.add_exception_handler(ApplicationError, handle_application_error)
    application.add_exception_handler(RequestValidationError, handle_validation_error)
    application.add_exception_handler(HTTPException, handle_http_error)
    application.add_exception_handler(Exception, handle_unexpected_error)
