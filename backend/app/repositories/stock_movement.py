
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.pagination import get_offset
from app.models.stock_movement import StockMovement


def get_stock_movements(
    db: Session,
    business_id: UUID,
    product_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[StockMovement], int]:
    """Retrieve paginated stock movement history for a business."""

    filters = [StockMovement.business_id == business_id]

    if product_id is not None:
        filters.append(StockMovement.product_id == product_id)

    total = db.scalar(
        select(func.count(StockMovement.id)).where(*filters)
    ) or 0

    statement = (
        select(StockMovement)
        .where(*filters)
        .order_by(
            StockMovement.created_at.desc(),
            StockMovement.id.desc(),
        )
        .offset(get_offset(page, page_size))
        .limit(page_size)
    )

    movements = list(db.scalars(statement).all())

    return movements, total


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
