
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ProductCreate(BaseModel):
    """Schema for creating a product."""

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    sku: str = Field(
        min_length=1,
        max_length=80,
    )

    category_id: UUID | None = None

    description: str | None = None

    unit_of_measure: str = Field(
        default="piece",
        min_length=1,
        max_length=30,
    )

    cost_price: Decimal = Field(
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    selling_price: Decimal = Field(
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    reorder_level: Decimal = Field(
        default=Decimal("0.000"),
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    is_active: bool = True

    @field_validator("name", "sku", "unit_of_measure")
    @classmethod
    def validate_required_strings(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator("description")
    @classmethod
    def validate_description(
        cls,
        value: str | None,
    ) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value


class ProductUpdate(BaseModel):
    """Schema for partially updating a product."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    sku: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
    )

    category_id: UUID | None = None

    description: str | None = None

    unit_of_measure: str | None = Field(
        default=None,
        min_length=1,
        max_length=30,
    )

    cost_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    selling_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    reorder_level: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    is_active: bool | None = None

    @field_validator(
        "name",
        "sku",
        "unit_of_measure",
    )
    @classmethod
    def validate_required_strings(
        cls,
        value: str | None,
    ) -> str:
        if value is None:
            raise ValueError("This field cannot be null.")

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator(
        "cost_price",
        "selling_price",
        "reorder_level",
        "is_active",
    )
    @classmethod
    def validate_non_nullable_fields(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")

        return value

    @field_validator("description")
    @classmethod
    def validate_description(
        cls,
        value: str | None,
    ) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError(
                "At least one product field must be provided."
            )

        return self


class ProductResponse(BaseModel):
    """Schema for returning product information."""

    id: UUID
    business_id: UUID
    category_id: UUID | None
    name: str
    sku: str
    description: str | None
    unit_of_measure: str
    cost_price: Decimal
    selling_price: Decimal
    reorder_level: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
