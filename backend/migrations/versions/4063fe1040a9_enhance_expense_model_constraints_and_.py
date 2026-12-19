
"""enhance expense model constraints and timestamps

Revision ID: 4063fe1040a9
Revises: a1ac0b090866
Create Date: 2026-12-19 20:08:38.837748

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4063fe1040a9"
down_revision: Union[str, Sequence[str], None] = "a1ac0b090866"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        "expenses",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_unique_constraint(
        "uq_expenses_business_id_id",
        "expenses",
        ["business_id", "id"],
    )

    op.create_check_constraint(
        "ck_expenses_amount_positive",
        "expenses",
        "amount > 0",
    )

    op.create_check_constraint(
        "ck_expenses_payment_method",
        "expenses",
        "payment_method IN ('Cash', 'M-Pesa', 'Card', 'Bank')",
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_constraint(
        "ck_expenses_payment_method",
        "expenses",
        type_="check",
    )

    op.drop_constraint(
        "ck_expenses_amount_positive",
        "expenses",
        type_="check",
    )

    op.drop_constraint(
        "uq_expenses_business_id_id",
        "expenses",
        type_="unique",
    )

    op.drop_column("expenses", "updated_at")
