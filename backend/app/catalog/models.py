from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Record:
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[object] = mapped_column(JSON, nullable=True)
    tags: Mapped[object] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Anime(Record, Base):
    __tablename__ = "animes"
    summary: Mapped[object] = mapped_column(JSON, nullable=True)
    cover_media_id: Mapped[str | None] = mapped_column(String(128))
    cover_url: Mapped[str | None] = mapped_column(String(2048))


class Scene(Record, Base):
    __tablename__ = "scenes"
    __table_args__ = (Index("ix_scenes_anime_order_id", "anime_id", "order", "id"),)
    anime_id: Mapped[str] = mapped_column(ForeignKey("animes.id", ondelete="RESTRICT"))
    image_alt: Mapped[object] = mapped_column(JSON, nullable=True)
    episode: Mapped[object] = mapped_column(JSON, nullable=True)
    description: Mapped[object] = mapped_column(JSON, nullable=True)
    image_media_id: Mapped[str | None] = mapped_column(String(128))
    image_url: Mapped[str | None] = mapped_column(String(2048))
    thumb_media_id: Mapped[str | None] = mapped_column(String(128))
    thumb_url: Mapped[str | None] = mapped_column(String(2048))
    order: Mapped[int | None] = mapped_column(Integer)
