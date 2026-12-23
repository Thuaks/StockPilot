
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class BusinessCreate(BaseModel):
    """Validate business registration details."""

    name: str = Field(min_length=2, max_length=150)
    business_type: str | None = Field(default=None, max_length=80)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = None
    country: str | None = Field(default=None, max_length=80)
    currency: str = Field(default="KES", min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Business name must contain at least 2 characters.")
        return value

    @field_validator(
        "business_type",
        "phone",
        "address",
        "country",
    )
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3:
            raise ValueError("Currency must contain exactly 3 characters.")
        return value


class BusinessResponse(BaseModel):
    """Return business details together with the user's membership role."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    business_type: str | None
    email: str | None
    phone: str | None
    address: str | None
    country: str | None
    currency: str
    role: str
    created_at: datetime
