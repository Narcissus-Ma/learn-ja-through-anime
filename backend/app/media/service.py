import hashlib
import os
import warnings
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from sqlalchemy import select

from app.core.errors import ApplicationError, FieldError
from app.core.storage import StorageError
from app.media import repository, storage
from app.media.models import Media


def raw(session, row):
    refs = [
        {"ownerType": ref.owner_type, "ownerId": ref.owner_id, "field": ref.field}
        for ref in repository.references(session, row.id)
    ]
    return {
        "id": row.id,
        "url": f"/media/{row.id}",
        "originalName": row.original_name,
        "mimeType": row.mime_type,
        "size": row.size,
        "width": row.width,
        "height": row.height,
        "checksum": row.checksum,
        "createdAt": row.created_at.replace(tzinfo=UTC),
        "status": row.status,
        "references": refs,
        "referenceCount": len(refs),
    }


def upload(session, settings, upload, *, commit=True):
    filename = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(filename).suffix.lower()
    expected = {
        ".jpg": ("JPEG", "image/jpeg"),
        ".jpeg": ("JPEG", "image/jpeg"),
        ".png": ("PNG", "image/png"),
        ".webp": ("WEBP", "image/webp"),
    }.get(extension)
    if not expected or upload.content_type != expected[1]:
        raise ApplicationError(
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            "仅支持 MIME 与扩展名一致的 JPEG、PNG、WebP 图片",
        )
    key = uuid4().hex
    temporary = storage.path(settings, key + ".tmp")
    final = storage.path(settings, key)
    published = False
    temporary_created = False
    try:
        digest = hashlib.sha256()
        size = 0
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        temporary_created = True
        with os.fdopen(descriptor, "wb") as output:
            while chunk := upload.file.read(65536):
                size += len(chunk)
                if size > settings.upload_max_bytes:
                    raise ApplicationError(413, "PAYLOAD_TOO_LARGE", "图片文件过大")
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        width, height = validate_image(temporary, expected, settings.upload_max_pixels)
        # 硬链接提供原子发布与不可覆盖语义，随后移除同目录临时名。
        os.link(temporary, final)
        published = True
        temporary.unlink()
        storage.sync_directory(settings)
        row = Media(
            id=key,
            storage_key=key,
            original_name=filename[:255],
            mime_type=expected[1],
            size=size,
            width=width,
            height=height,
            checksum=digest.hexdigest(),
            created_at=datetime.now(UTC),
            status="ready",
        )
        if commit:
            repository.begin_write(session)
        session.add(row)
        session.flush()
        result = raw(session, row)
        if commit:
            session.commit()
        return result
    except BaseException as exc:
        session.rollback()
        if published:
            storage.unlink(settings, key)
        if isinstance(exc, OSError):
            raise StorageError("素材写入失败，请检查存储后重试") from exc
        raise
    finally:
        if temporary_created:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as exc:
                raise StorageError("素材临时文件清理失败") from exc


def listing(session, page, page_size, unused):
    rows = list(
        session.scalars(select(Media).order_by(Media.created_at.desc(), Media.id))
    )
    items = [raw(session, row) for row in rows]
    if unused:
        items = [item for item in items if item["referenceCount"] == 0]
    return {
        "items": items[(page - 1) * page_size : page * page_size],
        "total": len(items),
        "page": page,
        "pageSize": page_size,
    }


def delete(session, settings, identifier):
    repository.begin_write(session)
    row = repository.get(session, Media, identifier)
    refs = repository.references(session, identifier)
    if refs:
        raise ApplicationError(
            409,
            "RESOURCE_IN_USE",
            "素材仍被内容引用",
            [
                FieldError(
                    field=f"{ref.owner_type}.{ref.owner_id}.{ref.field}",
                    message="此条目仍在引用素材",
                )
                for ref in refs
            ],
        )
    row.status = "deleting"
    key = row.storage_key
    session.commit()
    storage.unlink(settings, key)
    repository.begin_write(session)
    row = session.get(Media, identifier)
    if row is not None:
        session.delete(row)
    session.commit()


def validate_image(source, expected, maximum_pixels):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(source) as image:
                if image.width * image.height > maximum_pixels:
                    raise ApplicationError(413, "PAYLOAD_TOO_LARGE", "图片像素数过大")
                if image.format != expected[0]:
                    raise ApplicationError(
                        415, "UNSUPPORTED_MEDIA_TYPE", "图片内容与扩展名不一致"
                    )
                if getattr(image, "n_frames", 1) != 1:
                    raise ApplicationError(422, "VALIDATION_ERROR", "暂不支持动画图片")
                width, height = image.size
                image.verify()
            with Image.open(source) as image:
                image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ApplicationError(413, "PAYLOAD_TOO_LARGE", "图片像素数过大") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ApplicationError(422, "VALIDATION_ERROR", "图片内容损坏") from exc
    return width, height
