import re
from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from sqlalchemy import delete

from app.core.errors import ApplicationError, FieldError
from app.media import storage
from app.media.models import Media, MediaReference


def collect(data):
    result = set()
    for field in ("cover", "image", "thumb"):
        if identifier := data.get(f"{field}_media_id"):
            result.add((identifier, field))
    description = data.get("description")
    descriptions = description if isinstance(description, dict) else {None: description}
    for locale, text in descriptions.items():
        tokens = MarkdownIt("commonmark", {"html": False}).parse(text or "")
        while tokens:
            token = tokens.pop()
            if token.type != "image":
                if token.children:
                    tokens.extend(token.children)
                continue
            source = token.attrGet("src") or ""
            parsed = urlsplit(source)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                continue
            match = re.fullmatch(r"/media/([A-Za-z0-9_-]{1,128})", source)
            if not match:
                raise ApplicationError(
                    422, "VALIDATION_ERROR", "正文中的本地图片必须使用规范素材地址"
                )
            result.add((match[1], f"description.{locale}" if locale else "description"))
    return result


def clear(session, owner_type, owner_id):
    session.execute(
        delete(MediaReference).where(
            MediaReference.owner_type == owner_type, MediaReference.owner_id == owner_id
        )
    )


def replace(session, owner_type, owner_id, data):
    refs = collect(data)
    for identifier, field in sorted(refs):
        row = session.get(Media, identifier)
        if row is None or row.status != "ready":
            raise ApplicationError(
                422,
                "VALIDATION_ERROR",
                "引用素材不存在或不可用",
                [FieldError(field=field, message="请选择可用素材")],
            )
        with storage.open_file(session.info["settings"], row.storage_key):
            pass
    clear(session, owner_type, owner_id)
    session.add_all(
        [
            MediaReference(
                media_id=identifier,
                owner_type=owner_type,
                owner_id=owner_id,
                field=field,
            )
            for identifier, field in sorted(refs)
        ]
    )
