from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.responses import StreamingResponse

from app.auth.dependencies import DatabaseSession, require_session, require_write
from app.catalog.repository import begin_read
from app.catalog.schemas import PageResult
from app.core.errors import ApplicationError, ErrorResponse
from app.media import repository, service, storage
from app.media.models import Media
from app.media.schemas import MediaOutput

router = APIRouter(
    responses={
        code: {"model": ErrorResponse}
        for code in (401, 403, 404, 409, 413, 415, 422, 503)
    }
)


@router.post(
    "/api/v1/admin/media",
    status_code=201,
    response_model=MediaOutput,
    dependencies=[Depends(require_write)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                        "additionalProperties": False,
                    }
                }
            },
        }
    },
)
async def upload(request: Request, session: DatabaseSession):
    settings = request.app.state.settings
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "multipart/form-data"
    ):
        raise ApplicationError(
            415, "UNSUPPORTED_MEDIA_TYPE", "请使用 multipart/form-data 上传图片"
        )
    limit = settings.upload_max_bytes + 65536

    async def bounded_stream():
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > limit:
                raise ApplicationError(413, "PAYLOAD_TOO_LARGE", "上传请求过大")
            yield chunk

    parser = MultiPartParser(
        request.headers, bounded_stream(), max_files=1, max_fields=0, max_part_size=1024
    )
    try:
        form = await parser.parse()
    except BaseException as exc:
        # 流限制或客户端断连也需要清理解析器已创建的临时文件。
        for handle in parser._files_to_close_on_error:
            handle.close()
        if isinstance(exc, (MultiPartException, MultipartParseError)):
            raise ApplicationError(
                422, "VALIDATION_ERROR", "请上传且仅上传一个 file 文件"
            ) from exc
        raise
    try:
        if len(form.multi_items()) != 1 or not isinstance(form.get("file"), UploadFile):
            raise ApplicationError(
                422, "VALIDATION_ERROR", "请上传且仅上传一个 file 文件"
            )
        return await run_in_threadpool(service.upload, session, settings, form["file"])
    finally:
        await form.close()
        # 截断的 multipart 可能正常返回，但未完成文件不在 form 中。
        for handle in parser._files_to_close_on_error:
            handle.close()


@router.get(
    "/api/v1/admin/media",
    response_model=PageResult[MediaOutput],
    dependencies=[Depends(require_session)],
)
def listing(
    session: DatabaseSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    unused: bool = False,
):
    begin_read(session)
    return service.listing(session, page, page_size, unused)


@router.delete(
    "/api/v1/admin/media/{identifier}",
    status_code=204,
    dependencies=[Depends(require_write)],
)
def delete(identifier: str, request: Request, session: DatabaseSession):
    service.delete(session, request.app.state.settings, identifier)
    return Response(status_code=204)


@router.get(
    "/media/{identifier}",
    dependencies=[Depends(require_session)],
    responses={
        200: {
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in ("image/jpeg", "image/png", "image/webp")
            }
        }
    },
)
def read(identifier: str, request: Request, session: DatabaseSession):
    begin_read(session)
    row = repository.get(session, Media, identifier)
    if row.status != "ready":
        raise ApplicationError(404, "NOT_FOUND", "素材不可用")
    handle = storage.open_file(request.app.state.settings, row.storage_key)
    mime_type = row.mime_type
    session.rollback()

    def chunks():
        try:
            while chunk := handle.read(65536):
                yield chunk
        finally:
            handle.close()

    return ClosingStream(
        chunks(),
        handle=handle,
        media_type=mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


class ClosingStream(StreamingResponse):
    def __init__(self, *args, handle, **kwargs):
        super().__init__(*args, **kwargs)
        self.handle = handle

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.handle.close()
