
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


ZERO = Decimal("0.00")


class SaleItemCreate(BaseModel):
    """Schema for an item included in a sale."""

    product_id: UUID

    quantity: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    discount_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    tax_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )


class SaleCreate(BaseModel):
    """Schema for creating a new sale."""

    sale_number: str = Field(
        min_length=1,
        max_length=50,
    )

    customer_id: UUID | None = None

    sale_source: Literal["POS", "MANUAL"] = "MANUAL"

    discount_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    tax_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    items: list[SaleItemCreate] = Field(
        min_length=1,
    )

    @field_validator("sale_number")
    @classmethod
    def validate_sale_number(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Sale number cannot be empty.")

        return value

    @model_validator(mode="after")
    def validate_unique_products(self) -> Self:
        product_ids = [
            item.product_id
            for item in self.items
        ]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError(
                "A product can only appear once in a sale."
            )

        return self


class SaleItemUpdate(BaseModel):
    """Schema for updating an item in a draft sale."""

    product_id: UUID

    quantity: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    discount_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    tax_amount: Decimal = Field(
        default=ZERO,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )


class SaleUpdate(BaseModel):
    """Schema for updating an existing draft sale."""

    customer_id: UUID | None = None

    sale_source: Literal["POS", "MANUAL"] | None = None

    discount_amount: Decimal | None = Field(
        default=None,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    tax_amount: Decimal | None = Field(
        default=None,
        ge=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    items: list[SaleItemUpdate] | None = Field(
        default=None,
        min_length=1,
    )

    @field_validator("sale_source")
    @classmethod
    def validate_sale_source(
        cls,
        value: str | None,
    ) -> str:
        if value is None:
            raise ValueError("Sale source cannot be null.")

        return value

    @field_validator("discount_amount", "tax_amount")
    @classmethod
    def validate_amounts(
        cls,
        value: Decimal | None,
    ) -> Decimal:
        if value is None:
            raise ValueError("Amount cannot be null.")

        return value

    @field_validator("items")
    @classmethod
    def validate_items(
        cls,
        value: list[SaleItemUpdate] | None,
    ) -> list[SaleItemUpdate] | None:
        if value is not None:
            product_ids = [
                item.product_id
                for item in value
            ]

            if len(product_ids) != len(set(product_ids)):
                raise ValueError(
                    "A product can only appear once in a sale."
                )

        return value

    @model_validator(mode="after")
    def validate_update_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError(
                "At least one sale field must be provided."
            )

        return self


class PaymentCreate(BaseModel):
    """Schema for recording a payment against a sale."""

    amount: Decimal = Field(
        gt=ZERO,
        max_digits=14,
        decimal_places=2,
    )

    payment_method: Literal[
        "Cash",
        "M-Pesa",
        "Card",
        "Bank",
    ]

    transaction_reference: str | None = Field(
        default=None,
        max_length=100,
    )

    @field_validator("transaction_reference")
    @classmethod
    def validate_transaction_reference(
        cls,
        value: str | None,
    ) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value


class SaleItemResponse(BaseModel):
    """Schema for returning sale item information."""

    id: UUID
    business_id: UUID
    sale_id: UUID
    product_id: UUID
    product_name: str
    product_description: str | None
    sku: str
    quantity: Decimal
    unit_price: Decimal
    unit_cost: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class PaymentResponse(BaseModel):
    """Schema for returning payment information."""

    id: UUID
    business_id: UUID
    sale_id: UUID
    amount: Decimal
    payment_method: str
    transaction_reference: str | None
    payment_date: datetime
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SaleResponse(BaseModel):
    """Schema for returning sale information."""

    id: UUID
    business_id: UUID
    customer_id: UUID | None
    sale_number: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    status: str
    payment_status: str
    sale_source: str
    sale_date: datetime
    created_by: UUID
    created_at: datetime

    items: list[SaleItemResponse] = Field(
        default_factory=list,
    )

    payments: list[PaymentResponse] = Field(
        default_factory=list,
    )

    model_config = ConfigDict(from_attributes=True)
