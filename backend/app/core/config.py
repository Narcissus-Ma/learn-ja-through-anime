from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    debug: bool = False
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)
    workers: int = Field(default=1, ge=1, le=1)
    data_dir: Path = Path(".local-data")
    backup_dir: Path = Path(".local-backups")
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"],
        min_length=1,
    )
    cookie_secure: bool = False
    session_lifetime_seconds: int = Field(default=7 * 24 * 60 * 60, gt=0)
    upload_max_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    upload_max_pixels: int = Field(default=40_000_000, gt=0)

    @field_validator("data_dir", "backup_dir")
    @classmethod
    def normalize_directory(cls, value: Path) -> Path:
        # 相对路径始终以进程工作目录为准，不在校验时创建目录。
        return value.expanduser().absolute()

    @field_validator("allowed_origins")
    @classmethod
    def validate_origins(cls, values: list[str]) -> list[str]:
        for value in values:
            if any(character.isspace() for character in value):
                raise ValueError("允许来源不能包含空白字符")
            try:
                parsed = urlsplit(value)
                port = parsed.port
            except ValueError as exc:
                raise ValueError("允许来源必须是合法的 HTTP(S) 来源") from exc
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "?" in value
                or "#" in value
                or (port is not None and port < 1)
            ):
                raise ValueError("允许来源仅能包含协议、主机和可选端口")
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def validate_directories(self) -> Self:
        if self.data_dir.resolve() == self.backup_dir.resolve():
            raise ValueError("数据目录与备份目录必须不同")
        return self
