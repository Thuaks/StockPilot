
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class StockInRequest(BaseModel):
    """Schema for adding stock to inventory."""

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


class StockOutRequest(BaseModel):
    """Schema for removing stock from inventory."""

    product_id: UUID

    quantity: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=3,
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


class StockAdjustmentRequest(BaseModel):
    """Schema for correcting an inventory balance."""

    product_id: UUID

    adjustment_type: str = Field(
        pattern="^(INCREASE|DECREASE)$",
    )

    quantity: Decimal = Field(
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

    notes: str = Field(
        min_length=1,
        max_length=1000,
    )

    @field_validator("adjustment_type", mode="before")
    @classmethod
    def validate_adjustment_type(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "An explanation is required for stock adjustments."
            )

        return value


class InventoryResponse(BaseModel):
    """Schema for returning an inventory balance."""

    id: UUID
    business_id: UUID
    product_id: UUID
    quantity_on_hand: Decimal
    average_cost: Decimal
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StockMovementResponse(BaseModel):
    """Schema for returning stock movement history."""

    id: UUID
    business_id: UUID
    product_id: UUID
    movement_type: str
    quantity: Decimal
    unit_cost: Decimal
    reference_type: str | None
    reference_id: UUID | None
    notes: str | None
    created_by: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StockOperationResponse(BaseModel):
    """Schema for returning a stock operation result."""

    inventory: InventoryResponse
    movement: StockMovementResponse
