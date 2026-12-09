import re
from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, PlainSerializer, TypeAdapter

# Money is Decimal internally (never float) and a JSON number on the wire.
Money = Annotated[Decimal, PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
NonNegMoney = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Currency = Annotated[str, Field(pattern=r"^[A-Za-z]{3}$")]

_url = TypeAdapter(AnyHttpUrl)


def http_url(v: str | None) -> str | None:
    """Only http(s) URLs are accepted (blocks javascript: links rendered by the frontend)."""
    if v in (None, ""):
        return None
    _url.validate_python(v)
    return v


def valid_password(v: str) -> str:
    if len(v) < 8 or len(v) > 128:
        raise ValueError("Password must be 8-128 characters.")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must contain at least one letter and one number.")
    return v


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
