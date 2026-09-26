import hmac
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.models import AuthSession
from app.auth.service import unauthenticated
from app.core.database import get_session
from app.core.errors import ApplicationError
from app.core.security import csrf_token, token_hash

COOKIE_NAME = "learn_ja_session"
DatabaseSession = Annotated[Session, Depends(get_session)]


def require_origin(request: Request) -> None:
    origins = request.headers.getlist("origin")
    if (
        len(origins) != 1
        or origins[0] not in request.app.state.settings.allowed_origins
    ):
        raise ApplicationError(403, "FORBIDDEN", "请求来源不受信任")


def require_session(request: Request, session: DatabaseSession) -> AuthSession:
    token = request.cookies.get(COOKIE_NAME)
    if not token or len(token) > 128:
        raise unauthenticated()
    row = session.get(AuthSession, token_hash(token))
    if row is None or row.expires_at.replace(tzinfo=UTC) <= datetime.now(UTC):
        raise unauthenticated()
    return row


def require_write(
    request: Request, auth: Annotated[AuthSession, Depends(require_session)]
) -> AuthSession:
    require_origin(request)
    values = request.headers.getlist("x-csrf-token")
    if len(values) != 1 or not hmac.compare_digest(
        values[0].encode(), csrf_token(request.cookies[COOKIE_NAME]).encode()
    ):
        raise ApplicationError(403, "FORBIDDEN", "CSRF 校验失败")
    return auth
