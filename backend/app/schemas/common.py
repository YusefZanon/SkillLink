from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")


def strip_text(value):
    """Trims text before its length is checked, so a title of spaces counts as empty."""
    return value.strip() if isinstance(value, str) else value


class CamelModel(BaseModel):
    """JSON uses camelCase (matches the React app); Python uses snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class Page(CamelModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class Message(CamelModel):
    message: str
