
from datetime import datetime
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class PurchaseItemCreate(BaseModel):
    """Schema for an item included in a new purchase."""

    product_id: UUID

    quantity: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    unit_cost: Decimal = Field(
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )


class PurchaseCreate(BaseModel):
    """Schema for creating a purchase order."""

    supplier_id: UUID

    purchase_number: str = Field(
        min_length=1,
        max_length=50,
    )

    tax_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    items: list[PurchaseItemCreate] = Field(
        min_length=1,
    )

    @field_validator("purchase_number")
    @classmethod
    def validate_purchase_number(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Purchase number cannot be empty.")

        return value

    @model_validator(mode="after")
    def validate_unique_products(self) -> Self:
        product_ids = [
            item.product_id
            for item in self.items
        ]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError(
                "A product can only appear once in a purchase."
            )

        return self


class PurchaseItemUpdate(BaseModel):
    """Schema for updating an item in an existing purchase."""

    product_id: UUID

    quantity: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    unit_cost: Decimal = Field(
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )


class PurchaseUpdate(BaseModel):
    """Schema for updating a purchase before receiving begins."""

    supplier_id: UUID | None = None

    tax_amount: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    items: list[PurchaseItemUpdate] | None = Field(
        default=None,
        min_length=1,
    )

    @field_validator("supplier_id")
    @classmethod
    def validate_supplier_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("Supplier ID cannot be null.")

        return value

    @field_validator("tax_amount")
    @classmethod
    def validate_tax_amount(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Tax amount cannot be null.")

        return value

    @field_validator("items")
    @classmethod
    def validate_items(
        cls,
        value: list[PurchaseItemUpdate] | None,
    ) -> list[PurchaseItemUpdate] | None:
        if value is not None:
            product_ids = [
                item.product_id
                for item in value
            ]

            if len(product_ids) != len(set(product_ids)):
                raise ValueError(
                    "A product can only appear once in a purchase."
                )

        return value

    @model_validator(mode="after")
    def validate_update_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError(
                "At least one purchase field must be provided."
            )

        return self


class PurchaseItemReceive(BaseModel):
    """Schema for receiving part or all of a purchase item."""

    purchase_item_id: UUID

    quantity_received: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
    )

    unit_cost: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )


class PurchaseReceiveRequest(BaseModel):
    """Schema for recording a purchase delivery."""

    items: list[PurchaseItemReceive] = Field(
        min_length=1,
    )

    notes: str | None = Field(
        default=None,
        max_length=1000,
    )

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value

    @model_validator(mode="after")
    def validate_unique_items(self) -> Self:
        item_ids = [
            item.purchase_item_id
            for item in self.items
        ]

        if len(item_ids) != len(set(item_ids)):
            raise ValueError(
                "A purchase item can only appear once per receipt."
            )

        return self


class PurchaseItemResponse(BaseModel):
    """Schema for returning purchase item information."""

    id: UUID
    business_id: UUID
    purchase_id: UUID
    product_id: UUID
    quantity: Decimal
    received_quantity: Decimal
    unit_cost: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class PurchaseResponse(BaseModel):
    """Schema for returning purchase information."""

    id: UUID
    business_id: UUID
    supplier_id: UUID
    purchase_number: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    status: str
    purchase_date: datetime
    created_by: UUID
    created_at: datetime

    items: list[PurchaseItemResponse] = Field(
        default_factory=list,
    )

    model_config = ConfigDict(from_attributes=True)
