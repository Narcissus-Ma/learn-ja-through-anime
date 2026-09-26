import math
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.auth.models import Account, AuthSession
from app.auth.repository import begin_write, get_account, revoke_sessions
from app.auth.schemas import AccountInput, PasswordResetInput
from app.core.errors import ApplicationError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    token_hash,
    verify_password,
)


def unauthenticated() -> ApplicationError:
    return ApplicationError(401, "UNAUTHENTICATED", "账号、密码或会话无效")


def initialize_account(session: Session, username: str, password: str) -> None:
    try:
        AccountInput(username=username, password=password)
    except ValidationError:
        raise ApplicationError(
            422, "VALIDATION_ERROR", "账号或密码格式不正确"
        ) from None
    encoded = hash_password(password)
    try:
        begin_write(session)
        if get_account(session):
            raise ApplicationError(409, "ACCOUNT_EXISTS", "账号已初始化")
        session.add(
            Account(
                id=1, username=username, password_hash=encoded, credential_version=1
            )
        )
        session.commit()
    except Exception:
        session.rollback()
        raise


def reset_password(session: Session, password: str) -> None:
    try:
        PasswordResetInput(new_password=password)
    except ValidationError:
        raise ApplicationError(422, "VALIDATION_ERROR", "密码格式不正确") from None
    encoded = hash_password(password)
    try:
        begin_write(session)
        account = get_account(session)
        if account is None:
            raise ApplicationError(404, "ACCOUNT_NOT_FOUND", "尚未初始化账号")
        account.password_hash = encoded
        account.credential_version += 1
        revoke_sessions(session)
        session.commit()
    except Exception:
        session.rollback()
        raise


def authenticate(
    session: Session, username: str, password: str, lifetime: int
) -> tuple[Account, AuthSession, str]:
    account = get_account(session)
    encoded = account.password_hash if account else DUMMY_PASSWORD_HASH
    version = account.credential_version if account else None
    valid = verify_password(encoded, password)
    if not valid or account is None or account.username != username:
        raise unauthenticated()
    try:
        begin_write(session)
        account = get_account(session)
        if account is None or account.credential_version != version:
            raise unauthenticated()
        now = datetime.now(UTC)
        session.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
        token = secrets.token_urlsafe(32)
        row = AuthSession(
            token_hash=token_hash(token),
            account_id=account.id,
            expires_at=now + timedelta(seconds=lifetime),
        )
        session.add(row)
        session.commit()
        return account, row, token
    except Exception:
        session.rollback()
        raise


def change_password(
    session: Session, auth: AuthSession, current: str, new: str
) -> None:
    account = get_account(session)
    if account is None or not verify_password(account.password_hash, current):
        raise unauthenticated()
    version = account.credential_version
    digest = auth.token_hash
    encoded = hash_password(new)
    try:
        begin_write(session)
        account = get_account(session)
        row = session.get(AuthSession, digest)
        if (
            account is None
            or account.credential_version != version
            or row is None
            or row.expires_at.replace(tzinfo=UTC) <= datetime.now(UTC)
        ):
            raise unauthenticated()
        account.password_hash = encoded
        account.credential_version += 1
        revoke_sessions(session)
        session.commit()
    except Exception:
        session.rollback()
        raise


class LoginLimiter:
    """单进程限速，先预留尝试名额以限制并发密码计算。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._attempts: dict[tuple[str, ...], list[tuple[float, str]]] = {}

    def reserve(self, ip: str, username: str) -> str:
        now = time.monotonic()
        keys = [((ip, username), 5), ((ip,), 20)]
        with self._lock:
            self._attempts = {
                key: [item for item in items if item[0] > now - 300]
                for key, items in self._attempts.items()
                if any(item[0] > now - 300 for item in items)
            }
            for key, limit in keys:
                items = self._attempts.get(key, [])
                if len(items) >= limit:
                    retry = max(1, math.ceil(items[0][0] + 300 - now))
                    raise ApplicationError(
                        429,
                        "RATE_LIMITED",
                        "登录尝试过于频繁",
                        headers={"Retry-After": str(retry)},
                    )
            ticket = secrets.token_hex(16)
            for key, _ in keys:
                self._attempts.setdefault(key, []).append((now, ticket))
            return ticket

    def success(self, ticket: str) -> None:
        with self._lock:
            for key in list(self._attempts):
                self._attempts[key] = [
                    item for item in self._attempts[key] if item[1] != ticket
                ]
                if not self._attempts[key]:
                    del self._attempts[key]
