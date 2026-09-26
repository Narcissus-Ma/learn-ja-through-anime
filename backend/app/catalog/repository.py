from sqlalchemy import func, select, text
from sqlalchemy.orm import defer

from app.catalog.models import Scene
from app.core.errors import ApplicationError


def begin_read(session):
    # SQLite legacy 模式的 SELECT 不自动 BEGIN；显式快照保证多次读取一致。
    session.rollback()
    session.execute(text("BEGIN"))


def begin_write(session):
    # 认证读取已开启事务；释放快照，取得写锁后再读取业务对象。
    session.rollback()
    session.execute(text("BEGIN IMMEDIATE"))


def get(session, model, identifier):
    row = session.get(model, identifier)
    if row is None:
        raise ApplicationError(404, "NOT_FOUND", "请求的资源不存在")
    return row


def all_rows(session, model):
    statement = select(model)
    if model is Scene:
        statement = statement.options(defer(Scene.description, raiseload=True))
    return list(session.scalars(statement))


def scene_count(session, identifier):
    return session.scalar(
        select(func.count()).select_from(Scene).where(Scene.anime_id == identifier)
    )


def ordered_scenes(session, anime_id=None, *, with_description=False):
    statement = select(Scene)
    if not with_description:
        statement = statement.options(defer(Scene.description, raiseload=True))
    if anime_id is not None:
        statement = statement.where(Scene.anime_id == anime_id)
    return list(
        session.scalars(
            statement.order_by(
                Scene.anime_id, Scene.order.is_(None), Scene.order, Scene.id
            )
        )
    )
