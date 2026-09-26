from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

Locale = Literal["zh-CN", "zh-TW", "en-US", "ja-JP"]
Text = StrictStr | dict[Locale, StrictStr | None] | None
Tags = list[StrictStr] | dict[Locale, list[StrictStr] | None] | None
EpisodeNumber = Annotated[
    StrictInt | StrictFloat,
    Field(ge=-(2**53 - 1), le=2**53 - 1, allow_inf_nan=False),
]
Episode = (
    EpisodeNumber | StrictStr | dict[Locale, EpisodeNumber | StrictStr | None] | None
)
Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
Version = Annotated[StrictInt, Field(gt=0)]


def values(value):
    return list(value.values()) if isinstance(value, dict) else [value]


class Input(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, extra="forbid")

    @field_validator("*", mode="after")
    @classmethod
    def canonical(cls, value):
        if isinstance(value, dict):
            return {
                key: value[key]
                for key in ("zh-CN", "zh-TW", "en-US", "ja-JP")
                if key in value
            }
        return value

    @model_validator(mode="after")
    def limits(self):
        for name, maximum in {
            "title": 200,
            "summary": 10000,
            "description": 200000,
            "image_alt": 2000,
            "episode": 200,
        }.items():
            for value in values(getattr(self, name, None)):
                if isinstance(value, str) and len(value) > maximum:
                    raise ValueError("文本过长")
        for tags in values(getattr(self, "tags", None)):
            if tags is not None and (
                len(tags) > 30 or any(len(tag) > 50 for tag in tags)
            ):
                raise ValueError("标签数量或长度超限")
        for prefix in ("cover", "image", "thumb"):
            media = getattr(self, f"{prefix}_media_id", None)
            url = getattr(self, f"{prefix}_url", None)
            if media is not None and url is not None:
                raise ValueError("素材与外链只能选择一种")
            if url is not None:
                parsed = urlsplit(url)
                _ = parsed.port  # 非数字或超范围端口由 urllib 拒绝
                if (
                    len(url) > 2048
                    or parsed.scheme not in ("http", "https")
                    or parsed.username is not None
                    or parsed.password is not None
                    or not parsed.hostname
                    or any(ord(c) < 33 for c in url)
                ):
                    raise ValueError("图片必须是有效 HTTP(S) 外链")
        return self


class AnimeInput(Input):
    title: Text
    summary: Text = None
    tags: Tags = None
    cover_media_id: Identifier | None = None
    cover_url: StrictStr | None = None

    @model_validator(mode="after")
    def required_content(self):
        if not any(isinstance(v, str) and v.strip() for v in values(self.title)):
            raise ValueError("请填写至少一种语言的标题")
        if self.cover_media_id is None and self.cover_url is None:
            raise ValueError("请提供封面")
        return self


class AnimeCreate(AnimeInput):
    id: Identifier = Field(default_factory=lambda: str(uuid4()))


class AnimeUpdate(AnimeInput):
    version: Version


class SceneInput(Input):
    anime_id: Identifier
    title: Text = None
    image_alt: Text = None
    episode: Episode = None
    tags: Tags = None
    description: Text = None
    image_media_id: Identifier | None = None
    image_url: StrictStr | None = None
    thumb_media_id: Identifier | None = None
    thumb_url: StrictStr | None = None
    order: Annotated[StrictInt, Field(ge=-(2**31), le=2**31 - 1)] | None = None

    @model_validator(mode="after")
    def required_image(self):
        if self.image_media_id is None and self.image_url is None:
            raise ValueError("请提供场景图片")
        return self


class SceneCreate(SceneInput):
    id: Identifier = Field(default_factory=lambda: str(uuid4()))


class SceneUpdate(SceneInput):
    version: Version


class Output(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class AnimeRead(Output):
    id: str
    title: str
    summary: str | None
    tags: list[str] | None
    cover_url: str | None
    scene_count: int


class SceneSummary(Output):
    id: str
    anime_id: str
    title: str | None
    image_url: str | None
    thumb_url: str | None
    image_alt: str | None
    tags: list[str] | None
    episode: str | int | float | None
    order: int | None
    created_at: datetime
    updated_at: datetime


class SceneDetail(SceneSummary):
    description: str | None
    prev_scene_id: str | None
    next_scene_id: str | None


class AnimeAdmin(Output):
    id: str
    title: Text
    summary: Text
    tags: Tags
    cover_media_id: str | None
    cover_url: str | None
    version: int
    created_at: datetime
    updated_at: datetime
    scene_count: int


class SceneAdminSummary(Output):
    id: str
    anime_id: str
    title: Text
    image_alt: Text
    tags: Tags
    episode: Episode
    order: int | None
    image_media_id: str | None
    image_url: str | None
    thumb_media_id: str | None
    thumb_url: str | None
    version: int
    created_at: datetime
    updated_at: datetime


class SceneAdminDetail(SceneAdminSummary):
    description: Text


class Items[T](Output):
    items: list[T]


class PageResult[T](Items[T]):
    total: int
    page: int
    page_size: int
