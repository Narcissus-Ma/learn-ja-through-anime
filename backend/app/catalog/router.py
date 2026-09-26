import re
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from app.auth.dependencies import DatabaseSession, require_session, require_write
from app.auth.models import AuthSession
from app.catalog import repository, service
from app.catalog.models import Anime, Scene
from app.catalog.schemas import (
    AnimeAdmin,
    AnimeCreate,
    AnimeRead,
    AnimeUpdate,
    Items,
    Locale,
    PageResult,
    SceneAdminDetail,
    SceneAdminSummary,
    SceneCreate,
    SceneDetail,
    SceneSummary,
    SceneUpdate,
)
from app.core.errors import ApplicationError, ErrorResponse

router = APIRouter(
    prefix="/api/v1",
    responses={
        code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 503)
    },
)


def require_catalog_read(
    session: DatabaseSession,
    _auth: Annotated[AuthSession, Depends(require_session)],
) -> None:
    repository.begin_read(session)


Read = [Depends(require_catalog_read)]
Write = [Depends(require_write)]
Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(alias="pageSize", ge=1, le=100)]


@router.get("/library/animes", response_model=Items[AnimeRead], dependencies=Read)
def library_animes(session: DatabaseSession, locale: Locale = "zh-CN"):
    return {
        "items": [
            service.localized(session, row, locale)
            for row in sorted(
                repository.all_rows(session, Anime), key=lambda row: row.id
            )
        ]
    }


@router.get("/library/animes/{identifier}", response_model=AnimeRead, dependencies=Read)
def library_anime(identifier: str, session: DatabaseSession, locale: Locale = "zh-CN"):
    return service.localized(
        session, repository.get(session, Anime, identifier), locale
    )


@router.get(
    "/library/animes/{identifier}/scenes",
    response_model=Items[SceneSummary],
    dependencies=Read,
)
def library_scenes(identifier: str, session: DatabaseSession, locale: Locale = "zh-CN"):
    repository.get(session, Anime, identifier)
    return {
        "items": [
            service.localized(session, row, locale)
            for row in repository.ordered_scenes(session, identifier)
        ]
    }


@router.get(
    "/library/scenes/{identifier}", response_model=SceneDetail, dependencies=Read
)
def library_scene(identifier: str, session: DatabaseSession, locale: Locale = "zh-CN"):
    return service.localized(
        session, repository.get(session, Scene, identifier), locale, True
    )


@router.get("/library/search", response_model=Items[SceneSummary], dependencies=Read)
def search(session: DatabaseSession, q: str = "", locale: Locale = "zh-CN"):
    return service.search(session, q, locale)


@router.get("/admin/animes", response_model=PageResult[AnimeAdmin], dependencies=Read)
def animes(
    session: DatabaseSession, q: str = "", page: Page = 1, page_size: PageSize = 20
):
    return service.admin_list(session, Anime, q, page, page_size)


@router.get(
    "/admin/scenes", response_model=PageResult[SceneAdminSummary], dependencies=Read
)
def scenes(
    session: DatabaseSession,
    q: str = "",
    page: Page = 1,
    page_size: PageSize = 20,
    anime_id: Annotated[str | None, Query(alias="animeId")] = None,
):
    return service.admin_list(session, Scene, q, page, page_size, anime_id)


@router.get("/admin/animes/{identifier}", response_model=AnimeAdmin, dependencies=Read)
def anime(identifier: str, session: DatabaseSession):
    return service.raw(session, repository.get(session, Anime, identifier))


@router.get(
    "/admin/scenes/{identifier}", response_model=SceneAdminDetail, dependencies=Read
)
def scene(identifier: str, session: DatabaseSession):
    return service.raw(session, repository.get(session, Scene, identifier))


@router.post(
    "/admin/animes", response_model=AnimeAdmin, dependencies=Write, status_code=201
)
def create_anime(payload: AnimeCreate, session: DatabaseSession):
    return service.save(session, Anime, payload)


@router.post(
    "/admin/scenes",
    response_model=SceneAdminDetail,
    dependencies=Write,
    status_code=201,
)
def create_scene(payload: SceneCreate, session: DatabaseSession):
    return service.save(session, Scene, payload)


@router.put("/admin/animes/{identifier}", response_model=AnimeAdmin, dependencies=Write)
def update_anime(identifier: str, payload: AnimeUpdate, session: DatabaseSession):
    return service.save(session, Anime, payload, identifier)


@router.put(
    "/admin/scenes/{identifier}", response_model=SceneAdminDetail, dependencies=Write
)
def update_scene(identifier: str, payload: SceneUpdate, session: DatabaseSession):
    return service.save(session, Scene, payload, identifier)


def match_version(request):
    values = request.headers.getlist("if-match")
    if len(values) != 1 or not re.fullmatch(r'"[1-9][0-9]{0,18}"', values[0]):
        raise ApplicationError(
            422, "VALIDATION_ERROR", "请提供带引号的正整数 If-Match 版本"
        )
    return int(values[0][1:-1])


@router.delete("/admin/animes/{identifier}", dependencies=Write, status_code=204)
def delete_anime(identifier: str, request: Request, session: DatabaseSession):
    service.delete(session, Anime, identifier, match_version(request))
    return Response(status_code=204)


@router.delete("/admin/scenes/{identifier}", dependencies=Write, status_code=204)
def delete_scene(identifier: str, request: Request, session: DatabaseSession):
    service.delete(session, Scene, identifier, match_version(request))
    return Response(status_code=204)


class CatalogNoStoreMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        from starlette.datastructures import MutableHeaders

        async def private_send(message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = "private, no-store"
            await send(message)

        protected = scope["type"] == "http" and scope.get("path", "").startswith(
            ("/api/v1/library/", "/api/v1/admin/", "/media/")
        )
        await self.app(scope, receive, private_send if protected else send)
