"""只读预检旧目录，再将完整内容和素材放入同一数据库事务。"""

import hashlib
import io
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote, urljoin, urlsplit

from markdown_it import MarkdownIt
from markdown_it.rules_inline.state_inline import StateInline
from pydantic import ValidationError
from sqlalchemy import select, text

from app.catalog.localization import resolve
from app.catalog.models import Anime, Scene
from app.catalog.schemas import AnimeCreate, SceneCreate
from app.core.config import Settings
from app.core.errors import ApplicationError
from app.maintenance.models import ImportManifest
from app.media import references, storage
from app.media.service import upload, validate_image

LOCALES = ("zh-CN", "zh-TW", "en-US", "ja-JP")
FORMATS = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
}


def validate_external_url(value):
    parsed = urlsplit(value)
    _ = parsed.port
    if (
        len(value) > 2048
        or parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or any(ord(character) < 33 for character in value)
    ):
        raise ValueError("图片必须是有效 HTTP(S) 外链")
    return value


@dataclass
class ImportPlan:
    root: Path
    image_base_url: str | None = None
    warnings: list[str] = field(default_factory=list)
    original: dict = field(default_factory=dict)
    animes: list[dict] = field(default_factory=list)
    scenes: list[dict] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    media: dict[str, bytes] = field(default_factory=dict)
    links: set[str] = field(default_factory=set)
    errors: list[dict] = field(default_factory=list)

    def report(self):
        encoded = json.dumps(
            {"files": self.files, "imageBaseUrl": self.image_base_url}, sort_keys=True
        ).encode()
        return {
            "importVersion": 1,
            "counts": {
                "animes": len(self.animes),
                "scenes": len(self.scenes),
                "media": len(self.media),
            },
            "checksum": hashlib.sha256(encoded).hexdigest(),
            "files": self.files,
            "externalLinks": sorted(self.links),
            "errors": self.errors,
            "warnings": self.warnings,
        }

    def read(self, value, base=None):
        if not isinstance(value, str) or not value or "\\" in value:
            raise ValueError("本地路径无效")
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
            raise ValueError("本地路径不得包含协议、查询参数或片段")
        path = unquote(parsed.path)
        if path.startswith("data/"):
            candidate = self.root / path.removeprefix("data/")
        else:
            if path.startswith("/"):
                raise ValueError("禁止绝对路径")
            candidate = (base or self.root) / path
        target = candidate.resolve(strict=True)
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ValueError("路径逃逸源目录或不是普通文件")
        content = target.read_bytes()
        key = target.relative_to(self.root).as_posix()
        self.files[key] = hashlib.sha256(content).hexdigest()
        return key, content

    def image(self, source, settings, base=None):
        parsed = urlsplit(source)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            validate_external_url(source)
            self.links.add(source)
            return source
        if source.startswith("/"):
            raise ValueError("禁止绝对图片路径")
        if not source.startswith("data/"):
            if self.image_base_url and not parsed.scheme and not parsed.netloc:
                target = urljoin(self.image_base_url.rstrip("/") + "/", source)
                validate_external_url(target)
                self.links.add(target)
                return target
            raise ValueError("非 data/ 图片路径需要 --image-base-url，请人工处理")
        key, content = self.read(source, base)
        expected = FORMATS.get(Path(key).suffix.lower())
        if expected is None:
            raise ValueError("仅支持 JPEG、PNG、WebP 本地图片")
        if len(content) > settings.upload_max_bytes:
            raise ValueError("图片文件过大")
        validate_image(io.BytesIO(content), expected, settings.upload_max_pixels)
        self.media[key] = content
        return "import-media:" + key


def description_path(record, locale):
    values = record.get("descriptionPathByLocale")
    if values is None:
        return record.get("descriptionPath")
    for key in (locale, "zh-CN"):
        if values.get(key) is not None:
            return values[key]
    return next(
        (value for value in values.values() if isinstance(value, str)),
        record.get("descriptionPath"),
    )


def rewrite_markdown(plan, markdown, base, settings, media_ids=None):
    parser = MarkdownIt("commonmark", {"html": False})
    environment = {}
    blocks = parser.parse(markdown, environment)
    replacements = []
    lines = markdown.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    for block in blocks:
        if block.type != "inline" or not block.map:
            continue
        start, end = (offsets[index] for index in block.map)
        segment = markdown[start:end]
        expected = [token for token in (block.children or []) if token.type == "image"]
        if not expected:
            continue
        code_spans = [
            match.span() for match in re.finditer(r"(`+).*?\1", segment, re.S)
        ]
        found = 0
        # 复杂且不能完整定位的语法会报错，避免误改正文与代码示例。
        pattern = r"(?<![\\])!\[(?:\\.|[^]\n])*\](?:\([^\n]*?\)|\[[^]\n]*\])?"
        for match in re.finditer(pattern, segment):
            if any(left <= match.start() < right for left, right in code_spans):
                continue
            candidate = match.group()
            parsed = parser.parseInline(candidate, environment)[0].children or []
            if len(parsed) != 1 or parsed[0].type != "image":
                continue
            token = parsed[0]
            found += 1
            source = token.attrGet("src") or ""
            target = (
                "/media/" + media_ids[source]
                if media_ids is not None and source in media_ids
                else source
                if media_ids is not None
                else plan.image(source, settings, base)
            )
            if source == target:
                continue
            inline = StateInline(candidate, parser, environment, [])
            bracket = parser.helpers.parseLinkLabel(inline, 1, False) + 1
            if bracket <= 1:
                raise ValueError("无法安全定位 Markdown 图片说明")
            if candidate[bracket:].startswith("("):
                changed = candidate
                for value in dict.fromkeys((source, unquote(source))):
                    if value in changed[bracket:]:
                        changed = changed[:bracket] + changed[bracket:].replace(
                            value, target, 1
                        )
                        break
                if changed == candidate:
                    raise ValueError("无法安全重写 Markdown 图片地址")
            else:
                title = token.attrGet("title")
                if title and ('"' in title or "\n" in title):
                    raise ValueError("无法安全重写 Markdown 图片标题")
                suffix = f' "{title}"' if title else ""
                changed = candidate[:bracket] + f"({target}{suffix})"
            replacements.append((start + match.start(), start + match.end(), changed))
        if found != len(expected):
            raise ValueError("无法安全定位 Markdown 图片，请人工调整语法")
    for start, end, target in reversed(replacements):
        markdown = markdown[:start] + target + markdown[end:]
    return markdown


def inspect_source(
    source: Path, settings: Settings | None = None, *, image_base_url: str | None = None
) -> ImportPlan:
    # dry-run 不读取运行配置，也不初始化持久目录。
    settings = settings or Settings(_env_file=None)
    plan = ImportPlan(source.resolve(), image_base_url=image_base_url)
    try:
        if image_base_url:
            validate_external_url(image_base_url)
        _, data = plan.read("index.json")
        plan.original = json.loads(data)
        if not isinstance(plan.original, dict):
            raise ValueError("索引必须是对象")
        for collection in ("animes", "scenes"):
            if not isinstance(plan.original.get(collection), list):
                raise ValueError(f"{collection} 必须是数组")
    except (OSError, ValueError) as exc:
        plan.errors.append({"record": "index.json", "message": str(exc)})
        return plan
    anime_ids = {
        row.get("id")
        for row in plan.original["animes"]
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    }
    for collection, schema in (("animes", AnimeCreate), ("scenes", SceneCreate)):
        identifiers = set()
        for position, original in enumerate(plan.original[collection]):
            label = f"{collection}[{position}]"
            try:
                if not isinstance(original, dict):
                    raise ValueError("条目必须是对象")
                record = deepcopy(original)
                identifier = record.get("id")
                if not isinstance(identifier, str):
                    raise ValueError("ID 必须是字符串")
                if identifier in identifiers:
                    raise ValueError("重复 ID")
                identifiers.add(identifier)
                if collection == "scenes" and (
                    not isinstance(record.get("animeId"), str)
                    or record.get("animeId") not in anime_ids
                ):
                    raise ValueError("场景引用不存在的动漫")
                timestamps = {}
                for key in ("createdAt", "updatedAt"):
                    value = record.get(key)
                    if value is not None:
                        if not isinstance(value, str):
                            raise ValueError("时间字段必须是 ISO 日期字符串")
                        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
                        if date.tzinfo is None:
                            raise ValueError("时间字段必须包含时区")
                        timestamps[key] = date.astimezone(UTC)
                if collection == "scenes":
                    paths = record.get("descriptionPathByLocale")
                    if paths is not None and (
                        not isinstance(paths, dict)
                        or any(
                            key not in LOCALES
                            or not isinstance(value, (str, type(None)))
                            for key, value in paths.items()
                        )
                    ):
                        raise ValueError("正文路径语言字典无效")
                    if record.get("descriptionPath") is not None and not isinstance(
                        record["descriptionPath"], str
                    ):
                        raise ValueError("正文路径必须是字符串")
                    bodies = {}
                    # 先验证内嵌字段类型，再按照旧前端的空字符串行为取正文。
                    SceneCreate.model_validate(
                        {
                            key: value
                            for key, value in record.items()
                            if key
                            in {
                                f.alias or f_name
                                for f_name, f in SceneCreate.model_fields.items()
                            }
                            and key not in ("imageUrl", "thumbUrl")
                        }
                        | {"imageMediaId": "validation"}
                    )
                    for locale in LOCALES:
                        body = resolve(record.get("description"), locale)
                        base = plan.root
                        if not body:
                            path = description_path(record, locale)
                            if path:
                                if not path.startswith("data/"):
                                    raise ValueError("非 data/ 正文路径需要人工处理")
                                key, data = plan.read(path)
                                body = data.decode("utf-8")
                                base = (plan.root / key).parent
                        if body is None:
                            body = ""
                        if not isinstance(body, str):
                            raise ValueError(f"{locale} 正文必须是文本")
                        bodies[locale] = rewrite_markdown(plan, body, base, settings)
                    record["description"] = bodies
                known = {f.alias or name for name, f in schema.model_fields.items()}
                payload = {key: value for key, value in record.items() if key in known}
                images = {}
                for prefix in ("cover", "image", "thumb"):
                    key = prefix + "Url"
                    if payload.get(key) is not None:
                        if not isinstance(payload[key], str):
                            raise ValueError("图片地址必须是字符串")
                        image = plan.image(payload[key], settings)
                        payload[key] = image
                        if image.startswith("import-media:"):
                            images[prefix + "_media_id"] = image
                            payload.pop(key)
                            payload[prefix + "MediaId"] = "validation"
                validated = schema.model_validate(payload)
                values = validated.model_dump()
                # API 写入会规范化语言顺序，导入必须保留旧 fallback 的原始顺序。
                for name, definition in schema.model_fields.items():
                    alias = definition.alias or name
                    if isinstance(payload.get(alias), dict):
                        values[name] = payload[alias]
                values.update(images)
                now = datetime.now(UTC)
                values.update(
                    created_at=timestamps.get("createdAt", now),
                    updated_at=timestamps.get(
                        "updatedAt", timestamps.get("createdAt", now)
                    ),
                    version=1,
                )
                getattr(plan, collection).append(values)
            except (OSError, ValueError, ValidationError, ApplicationError) as exc:
                plan.errors.append({"record": label, "message": str(exc)})
    for path in plan.root.rglob("*.md"):
        if path.relative_to(plan.root).as_posix() not in plan.files:
            plan.warnings.append(f"未引用 Markdown：{path.relative_to(plan.root)}")
    return plan


def import_content(session, settings, plan: ImportPlan):
    if plan.errors:
        raise ApplicationError(422, "IMPORT_INVALID", "导入预检失败，请修复逐条错误")
    report = plan.report()
    published = []
    session.info["settings"] = settings
    try:
        session.rollback()
        session.execute(text("BEGIN IMMEDIATE"))
        if session.get(ImportManifest, report["checksum"]) is not None:
            session.rollback()
            return "noop"
        if session.scalar(select(ImportManifest.checksum).limit(1)):
            raise ApplicationError(409, "IMPORT_CHANGED", "已导入过其他输入，拒绝覆盖")
        if session.scalar(select(Anime.id).limit(1)) or session.scalar(
            select(Scene.id).limit(1)
        ):
            raise ApplicationError(409, "IMPORT_NONEMPTY", "仅允许导入空内容库")
        replacements = {}
        for key, content in plan.media.items():
            item = upload(
                session,
                settings,
                SimpleNamespace(
                    filename=Path(key).name,
                    content_type=FORMATS[Path(key).suffix.lower()][1],
                    file=io.BytesIO(content),
                ),
                commit=False,
            )
            published.append(item["id"])
            replacements["import-media:" + key] = item["id"]
        for model, records in ((Anime, plan.animes), (Scene, plan.scenes)):
            for original in records:
                values = deepcopy(original)
                for name, value in values.items():
                    if name.endswith("_media_id") and value in replacements:
                        values[name] = replacements[value]
                if model is Scene:
                    for locale, body in values["description"].items():
                        values["description"][locale] = rewrite_markdown(
                            plan, body, plan.root, settings, media_ids=replacements
                        )
                row = model(**values)
                session.add(row)
                session.flush()
                references.replace(
                    session, "anime" if model is Anime else "scene", row.id, values
                )
        report["mediaMapping"] = replacements
        session.add(
            ImportManifest(
                checksum=report["checksum"],
                original=plan.original,
                manifest=report,
                created_at=datetime.now(UTC),
            )
        )
        session.commit()
        return "imported"
    except BaseException:
        session.rollback()
        for key in published:
            storage.unlink(settings, key)
        raise
