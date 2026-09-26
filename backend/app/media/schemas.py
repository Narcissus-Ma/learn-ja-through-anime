from datetime import datetime
from typing import Literal

from app.catalog.schemas import Output


class Reference(Output):
    owner_type: Literal["anime", "scene"]
    owner_id: str
    field: str


class MediaOutput(Output):
    id: str
    url: str
    original_name: str
    mime_type: str
    size: int
    width: int
    height: int
    checksum: str
    created_at: datetime
    status: Literal["ready", "deleting"]
    reference_count: int
    references: list[Reference]
