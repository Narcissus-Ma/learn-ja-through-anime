import unicodedata
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UsernameInput(BaseModel):
    username: str = Field(min_length=1, max_length=64)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if value != value.strip() or any(
            unicodedata.category(c).startswith("C") for c in value
        ):
            raise ValueError("用户名不能包含控制字符或两端空白")
        return value


class LoginInput(UsernameInput):
    password: str = Field(min_length=1, max_length=128)


class AccountInput(UsernameInput):
    password: str = Field(min_length=12, max_length=128)


class PasswordResetInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    new_password: str = Field(alias="newPassword", min_length=12, max_length=128)


class PasswordInput(PasswordResetInput):
    current_password: str = Field(alias="currentPassword", min_length=1, max_length=128)


class SessionOutput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    username: str
    expires_at: datetime = Field(alias="expiresAt")
    csrf_token: str = Field(alias="csrfToken")
