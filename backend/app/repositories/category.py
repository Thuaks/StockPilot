
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


def get_categories(
    db: Session,
    business_id: UUID,
) -> list[Category]:
    """Retrieve all categories belonging to a business."""

    statement = (
        select(Category)
        .where(Category.business_id == business_id)
        .order_by(Category.name.asc())
    )

    return list(db.scalars(statement).all())


def get_category_by_id(
    db: Session,
    business_id: UUID,
    category_id: UUID,
) -> Category | None:
    """Retrieve a category within a specific business."""

    statement = select(Category).where(
        Category.id == category_id,
        Category.business_id == business_id,
    )

    return db.scalar(statement)


def get_category_by_name(
    db: Session,
    business_id: UUID,
    name: str,
) -> Category | None:
    """Check whether a category name already exists in a business."""

    statement = select(Category).where(
        Category.business_id == business_id,
        Category.name == name,
    )

    return db.scalar(statement)


def create_category(
    db: Session,
    business_id: UUID,
    name: str,
    description: str | None = None,
) -> Category:
    """Create a category for a specific business."""

    category = Category(
        business_id=business_id,
        name=name,
        description=description,
    )

    db.add(category)
    db.flush()

    return category


def update_category(
    db: Session,
    category: Category,
    update_data: dict,
) -> Category:
    """Update the supplied category fields."""

    for field, value in update_data.items():
        setattr(category, field, value)

    db.flush()

    return category


def delete_category(
    db: Session,
    category: Category,
) -> None:
    """Delete a category."""

    db.delete(category)
    db.flush()
