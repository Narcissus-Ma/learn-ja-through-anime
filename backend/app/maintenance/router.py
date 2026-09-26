from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import func, select, text

from app.auth.dependencies import DatabaseSession, require_session
from app.catalog.models import Anime, Scene
from app.core.storage import resolve_storage
from app.maintenance.backup import APP_VERSION, files_in, latest_backup
from app.media.models import Media

router = APIRouter(prefix="/api/v1/admin", dependencies=[Depends(require_session)])


class Counts(BaseModel):
    animes: int
    scenes: int
    media: int


class BackupInfo(BaseModel):
    name: str
    createdAt: str
    size: int


class SystemInfo(BaseModel):
    appVersion: str
    databaseVersion: str
    counts: Counts
    mediaBytes: int
    lastBackup: BackupInfo | None


@router.get("/system", response_model=SystemInfo)
def system(request: Request, session: DatabaseSession):
    settings = request.app.state.settings
    layout = resolve_storage(settings.data_dir)
    return {
        "appVersion": APP_VERSION,
        "databaseVersion": session.scalar(
            text("SELECT version_num FROM alembic_version")
        ),
        "counts": {
            name: session.scalar(select(func.count()).select_from(model))
            for name, model in (("animes", Anime), ("scenes", Scene), ("media", Media))
        },
        "mediaBytes": sum(path.stat().st_size for path in files_in(layout.media_dir)),
        "lastBackup": latest_backup(settings),
    }
