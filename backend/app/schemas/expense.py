
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


PaymentMethod = Literal["Cash", "M-Pesa", "Card", "Bank"]


class ExpenseCreate(BaseModel):
    """Schema for recording a new business expense."""

    category: str = Field(
        min_length=1,
        max_length=100,
    )

    description: str | None = Field(
        default=None,
        max_length=5000,
    )

    amount: Decimal = Field(
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    expense_date: date

    payment_method: PaymentMethod

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Expense category cannot be empty.")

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


class ExpenseUpdate(BaseModel):
    """Schema for partially updating an existing expense."""

    category: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    description: str | None = Field(
        default=None,
        max_length=5000,
    )

    amount: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=14,
        decimal_places=2,
    )

    expense_date: date | None = None

    payment_method: PaymentMethod | None = None

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Expense category cannot be null.")

        value = value.strip()

        if not value:
            raise ValueError("Expense category cannot be empty.")

        return value

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Expense amount cannot be null.")

        return value

    @field_validator("expense_date")
    @classmethod
    def validate_expense_date(cls, value: date | None) -> date:
        if value is None:
            raise ValueError("Expense date cannot be null.")

        return value

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(
        cls,
        value: PaymentMethod | None,
    ) -> PaymentMethod:
        if value is None:
            raise ValueError("Payment method cannot be null.")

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
    def validate_update_fields(self) -> "ExpenseUpdate":
        if not self.model_fields_set:
            raise ValueError(
                "At least one expense field must be provided."
            )

        return self


class ExpenseResponse(BaseModel):
    """Schema for returning expense information."""

    id: UUID
    business_id: UUID
    category: str
    description: str | None
    amount: Decimal
    expense_date: date
    payment_method: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
