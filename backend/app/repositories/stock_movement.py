
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.stock_movement import StockMovement


def get_stock_movements(
    db: Session,
    business_id: UUID,
    product_id: UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[StockMovement]:
    """Retrieve stock movement history for a business."""

    statement = select(StockMovement).where(
        StockMovement.business_id == business_id,
    )

    if product_id is not None:
        statement = statement.where(
            StockMovement.product_id == product_id,
        )

    statement = (
        statement
        .order_by(StockMovement.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def create_stock_movement(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    movement_type: str,
    quantity,
    unit_cost,
    created_by: UUID | None = None,
    reference_type: str | None = None,
    reference_id: UUID | None = None,
    notes: str | None = None,
) -> StockMovement:
    """Create a stock movement record."""

    movement = StockMovement(
        business_id=business_id,
        product_id=product_id,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=unit_cost,
        created_by=created_by,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
    )

    db.add(movement)
    db.flush()

    return movement
