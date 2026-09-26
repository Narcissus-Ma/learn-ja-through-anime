from sqlalchemy import select

from app.catalog.repository import begin_write, get  # noqa: F401
from app.media.models import MediaReference


def references(session, identifier):
    return list(
        session.scalars(
            select(MediaReference)
            .where(MediaReference.media_id == identifier)
            .order_by(
                MediaReference.owner_type, MediaReference.owner_id, MediaReference.field
            )
        )
    )
