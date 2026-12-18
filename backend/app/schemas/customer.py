
from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class CustomerCreate(BaseModel):
    """Schema for creating a customer."""

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    email: EmailStr | None = None

    phone: str | None = Field(
        default=None,
        max_length=30,
    )

    address: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Customer name cannot be empty.")

        return value

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value):
        if isinstance(value, str):
            value = value.strip()

            if not value:
                return None

        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value

    @field_validator("address")
    @classmethod
    def validate_address(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value


class CustomerUpdate(BaseModel):
    """Schema for partially updating a customer."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    email: EmailStr | None = None

    phone: str | None = Field(
        default=None,
        max_length=30,
    )

    address: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Customer name cannot be null.")

        value = value.strip()

        if not value:
            raise ValueError("Customer name cannot be empty.")

        return value

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value):
        if isinstance(value, str):
            value = value.strip()

            if not value:
                return None

        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value

    @field_validator("address")
    @classmethod
    def validate_address(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError(
                "At least one customer field must be provided."
            )

        return self


class CustomerResponse(BaseModel):
    """Schema for returning customer information."""

    id: UUID
    business_id: UUID
    name: str
    email: str | None
    phone: str | None
    address: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
