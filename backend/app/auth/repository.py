from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.auth.models import Account, AuthSession


def get_account(session: Session) -> Account | None:
    return session.scalar(select(Account).where(Account.id == 1))


def begin_write(session: Session) -> None:
    # 结束之前的只读快照，再取得 SQLite 写锁并重新读取凭据版本。
    session.rollback()
    session.execute(text("BEGIN IMMEDIATE"))


def revoke_sessions(session: Session) -> None:
    session.execute(delete(AuthSession))
