from datetime import datetime, timezone
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator

T = TypeVar("T")
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Response(BaseModel, Generic[T]):
    data: T
    message: str = "ok"


class ProjectInput(BaseModel):
    name: Name
    description: str = Field(default="", max_length=2000)


class ProjectView(ProjectInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    environment_names: list[str]

    @field_validator("created_at")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc)


class EnvironmentInput(BaseModel):
    name: Name
    base_url: str = Field(max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    variables: dict[str, str] = Field(default_factory=dict)

    @field_validator("base_url")
    @classmethod
    def check_url(cls, value: str) -> str:
        value = value.strip()
        if not value.lower().startswith(("http://", "https://")):
            raise ValueError("请填写 HTTP 或 HTTPS 地址")
        HttpUrl(value)
        return value

    @field_validator("headers", "variables")
    @classmethod
    def check_keys(cls, mapping: dict) -> dict:
        if any(not key or key != key.strip() for key in mapping):
            raise ValueError("键名不能为空或含首尾空格")
        return mapping

    @field_validator("headers")
    @classmethod
    def distinct_headers(cls, mapping: dict) -> dict:
        if len({key.lower() for key in mapping}) != len(mapping):
            raise ValueError("请求头名称重复")
        return mapping


class EnvironmentView(EnvironmentInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
