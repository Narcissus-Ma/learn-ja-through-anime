from datetime import UTC, datetime

from pydantic.alias_generators import to_camel

from app.catalog import repository
from app.catalog.localization import resolve
from app.catalog.models import Anime, Scene
from app.core.errors import ApplicationError, FieldError
from app.media import references


def raw(session, row, detail=True):
    result = {}
    for column in row.__table__.columns:
        name = column.name
        if name == "description" and not detail:
            continue
        value = getattr(row, name)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")
        result[to_camel(name)] = value
    if isinstance(row, Anime):
        result["sceneCount"] = repository.scene_count(session, row.id)
    return result


def localized(session, row, locale, detail=False):
    result = raw(session, row, detail)
    for name in ("title", "summary", "tags", "imageAlt", "episode", "description"):
        if name in result:
            result[name] = resolve(result[name], locale)
    for prefix in ("cover", "image", "thumb"):
        if media_id := result.get(f"{prefix}MediaId"):
            result[f"{prefix}Url"] = f"/media/{media_id}"
    for name in ("version", "coverMediaId", "imageMediaId", "thumbMediaId"):
        result.pop(name, None)
    if isinstance(row, Anime):
        if result["title"] is None:
            result["title"] = row.id
        result.pop("createdAt")
        result.pop("updatedAt")
    elif detail:
        ordered = repository.ordered_scenes(session, row.anime_id)
        position = next(i for i, item in enumerate(ordered) if item.id == row.id)
        result["prevSceneId"] = ordered[position - 1].id if position else None
        result["nextSceneId"] = (
            ordered[position + 1].id if position + 1 < len(ordered) else None
        )
    return result


def check_version(row, version):
    if row.version != version:
        raise ApplicationError(
            409, "VERSION_CONFLICT", "内容已被修改，请重新加载后重试"
        )


def save(session, model, payload, identifier=None):
    repository.begin_write(session)
    data = payload.model_dump()
    version = data.pop("version", None)
    if identifier is None:
        identifier = data.pop("id")
        if session.get(model, identifier) is not None:
            raise ApplicationError(
                409,
                "DUPLICATE_ID",
                "ID 已存在",
                [FieldError(field="id", message="请使用其他 ID")],
            )
        now = datetime.now(UTC)
        row = model(id=identifier, version=1, created_at=now, updated_at=now)
    else:
        row = repository.get(session, model, identifier)
        check_version(row, version)
        row.version += 1
        row.updated_at = datetime.now(UTC)
    if model is Scene:
        repository.get(session, Anime, data["anime_id"])
    for name, value in data.items():
        setattr(row, name, value)
    session.add(row)
    session.flush()
    references.replace(
        session, "anime" if model is Anime else "scene", identifier, data
    )
    result = raw(session, row)
    session.commit()
    return result


def delete(session, model, identifier, version):
    repository.begin_write(session)
    row = repository.get(session, model, identifier)
    check_version(row, version)
    if model is Anime:
        count = repository.scene_count(session, identifier)
        if count:
            raise ApplicationError(
                409, "RESOURCE_IN_USE", f"动漫仍有 {count} 个关联场景"
            )
    references.clear(session, "anime" if model is Anime else "scene", identifier)
    session.delete(row)
    session.commit()


def strings(value):
    if isinstance(value, dict):
        return [text for item in value.values() for text in strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in strings(item)]
    return [value] if isinstance(value, str) else []


def admin_list(session, model, q, page, page_size, anime_id=None):
    rows = repository.all_rows(session, model)
    needle = q.strip().casefold()
    rows = [
        row
        for row in rows
        if (anime_id is None or row.anime_id == anime_id)
        and (
            not needle
            or any(
                needle in item.casefold()
                for item in strings(row.title)
                + (strings(row.tags) if model is Scene else [])
            )
        )
    ]
    rows.sort(key=lambda row: row.id)
    rows.sort(key=lambda row: row.updated_at, reverse=True)
    return {
        "items": [
            raw(session, row, False)
            for row in rows[(page - 1) * page_size : page * page_size]
        ],
        "total": len(rows),
        "page": page,
        "pageSize": page_size,
    }


def search(session, q, locale):
    needle = q.strip().casefold()
    if not needle:
        return {"items": []}
    titles = {
        row.id: resolve(row.title, locale)
        for row in repository.all_rows(session, Anime)
    }
    items = []
    for row in repository.ordered_scenes(session, with_description=True):
        fields = [
            titles[row.anime_id],
            resolve(row.title, locale),
            resolve(row.tags, locale),
            resolve(row.description, locale),
        ]
        if any(
            needle in value.casefold() for field in fields for value in strings(field)
        ):
            items.append(localized(session, row, locale))
    return {"items": items}
