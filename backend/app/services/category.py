
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.repositories import category as category_repository


class CategoryNameConflictError(Exception):
    """Raised when a category name already exists in a business."""


class CategoryNotFoundError(Exception):
    """Raised when a category does not exist in a business."""


def get_categories(
    db: Session,
    business_id: UUID,
) -> list[Category]:
    """Retrieve all categories belonging to a business."""

    return category_repository.get_categories(
        db,
        business_id,
    )


def get_category(
    db: Session,
    business_id: UUID,
    category_id: UUID,
) -> Category:
    """Retrieve one category belonging to a business."""

    category = category_repository.get_category_by_id(
        db,
        business_id,
        category_id,
    )

    if category is None:
        raise CategoryNotFoundError(
            "Category not found."
        )

    return category


def create_category(
    db: Session,
    business_id: UUID,
    name: str,
    description: str | None = None,
) -> Category:
    """Create a category for a business."""

    existing_category = category_repository.get_category_by_name(
        db,
        business_id,
        name,
    )

    if existing_category is not None:
        raise CategoryNameConflictError(
            "A category with this name already exists."
        )

    try:
        category = category_repository.create_category(
            db,
            business_id,
            name,
            description,
        )

        db.commit()
        db.refresh(category)

        return category

    except IntegrityError:
        db.rollback()

        raise CategoryNameConflictError(
            "A category with this name already exists."
        )


def update_category(
    db: Session,
    business_id: UUID,
    category_id: UUID,
    update_data: dict,
) -> Category:
    """Update a category belonging to a business."""

    category = get_category(
        db,
        business_id,
        category_id,
    )

    new_name = update_data.get("name")

    if new_name is not None:
        existing_category = category_repository.get_category_by_name(
            db,
            business_id,
            new_name,
        )

        if (
            existing_category is not None
            and existing_category.id != category.id
        ):
            raise CategoryNameConflictError(
                "A category with this name already exists."
            )

    try:
        category = category_repository.update_category(
            db,
            category,
            update_data,
        )

        db.commit()
        db.refresh(category)

        return category

    except IntegrityError:
        db.rollback()

        raise CategoryNameConflictError(
            "A category with this name already exists."
        )


def delete_category(
    db: Session,
    business_id: UUID,
    category_id: UUID,
) -> None:
    """Delete a category without deleting its products."""

    category = get_category(
        db,
        business_id,
        category_id,
    )

    try:
        category_repository.delete_category(
            db,
            category,
        )

        db.commit()

    except IntegrityError:
        db.rollback()
        raise
