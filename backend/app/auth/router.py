from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.auth.dependencies import (
    COOKIE_NAME,
    DatabaseSession,
    require_origin,
    require_session,
    require_write,
)
from app.auth.models import AuthSession
from app.auth.repository import get_account
from app.auth.schemas import LoginInput, PasswordInput, SessionOutput
from app.auth.service import authenticate, change_password
from app.core.errors import ErrorResponse
from app.core.security import csrf_token

router = APIRouter(
    prefix="/api/v1/auth",
    tags=["认证"],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：凭据或会话无效"},
        500: {"model": ErrorResponse, "description": "INTERNAL_ERROR：服务器内部错误"},
        503: {
            "model": ErrorResponse,
            "description": "DATABASE_BUSY / STORAGE_UNAVAILABLE：数据库或存储暂不可用",
        },
    },
)

forbidden_response = {
    "model": ErrorResponse,
    "description": "FORBIDDEN：来源不受信任或 CSRF 校验失败",
}
validation_response = {
    "model": ErrorResponse,
    "description": "VALIDATION_ERROR：请求参数不正确",
}


class AuthNoStoreMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_no_store(message: Message) -> None:
            if message["type"] == "http.response.start" and scope.get(
                "path", ""
            ).startswith("/api/v1/auth"):
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_no_store)


@router.post(
    "/login",
    response_model=SessionOutput,
    dependencies=[Depends(require_origin)],
    responses={
        403: forbidden_response,
        422: validation_response,
        429: {
            "model": ErrorResponse,
            "description": "RATE_LIMITED：登录尝试过于频繁",
            "headers": {
                "Retry-After": {
                    "description": "距离下一次允许登录尝试的秒数",
                    "schema": {"type": "integer", "minimum": 1},
                },
            },
        },
    },
)
def login(
    payload: LoginInput, request: Request, response: Response, session: DatabaseSession
) -> SessionOutput:
    configuration = request.app.state.settings
    limiter = request.app.state.login_limiter
    ticket = limiter.reserve(
        request.client.host if request.client else "unknown", payload.username
    )
    account, auth, token = authenticate(
        session,
        payload.username,
        payload.password,
        configuration.session_lifetime_seconds,
    )
    limiter.success(ticket)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=configuration.session_lifetime_seconds,
        expires=auth.expires_at,
        httponly=True,
        secure=configuration.cookie_secure,
        samesite="lax",
        path="/",
    )
    return SessionOutput(
        username=account.username,
        expires_at=auth.expires_at,
        csrf_token=csrf_token(token),
    )


@router.get("/session", response_model=SessionOutput)
def current_session(
    request: Request,
    session: DatabaseSession,
    auth: Annotated[AuthSession, Depends(require_session)],
) -> SessionOutput:
    account = get_account(session)
    return SessionOutput(
        username=account.username,
        expires_at=auth.expires_at.replace(tzinfo=UTC),
        csrf_token=csrf_token(request.cookies[COOKIE_NAME]),
    )


def clear_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        secure=request.app.state.settings.cookie_secure,
        samesite="lax",
    )


@router.post("/logout", status_code=204, responses={403: forbidden_response})
def logout(
    request: Request,
    response: Response,
    session: DatabaseSession,
    auth: Annotated[AuthSession, Depends(require_write)],
) -> None:
    session.delete(auth)
    session.commit()
    clear_cookie(request, response)


@router.put(
    "/password",
    status_code=204,
    responses={403: forbidden_response, 422: validation_response},
)
def password(
    payload: PasswordInput,
    request: Request,
    response: Response,
    session: DatabaseSession,
    auth: Annotated[AuthSession, Depends(require_write)],
) -> None:
    change_password(session, auth, payload.current_password, payload.new_password)
    clear_cookie(request, response)
