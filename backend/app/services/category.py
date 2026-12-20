
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.repositories import category as category_repository
from app.services.audit import create_audit_log


CATEGORY_NAME_CONSTRAINT = "uq_categories_business_name"


def _is_category_name_unique_violation(
    exc: IntegrityError,
) -> bool:
    """Check whether an integrity error is caused by a duplicate category name."""

    diagnostics = getattr(exc.orig, "diag", None)
    constraint_name = getattr(
        diagnostics,
        "constraint_name",
        None,
    )

    return constraint_name == CATEGORY_NAME_CONSTRAINT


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
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Category:
    """Create a category and record the action in the same transaction."""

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

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="CATEGORY_CREATED",
            entity_type="Category",
            entity_id=category.id,
            details={
                "name": category.name,
                "description": category.description,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(category)

        return category

    except IntegrityError as exc:
        db.rollback()

        if _is_category_name_unique_violation(exc):
            raise CategoryNameConflictError(
                "A category with this name already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def update_category(
    db: Session,
    business_id: UUID,
    category_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Category:
    """Update a category and record its changes."""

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

    changes = {}

    for field in ("name", "description"):
        if field in update_data:
            changes[field] = {
                "old": getattr(category, field),
                "new": update_data[field],
            }

    try:
        category = category_repository.update_category(
            db,
            category,
            update_data,
        )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="CATEGORY_UPDATED",
            entity_type="Category",
            entity_id=category.id,
            details={
                "name": category.name,
                "changes": changes,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(category)

        return category

    except IntegrityError as exc:
        db.rollback()

        if _is_category_name_unique_violation(exc):
            raise CategoryNameConflictError(
                "A category with this name already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def delete_category(
    db: Session,
    business_id: UUID,
    category_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete a category and record the action without deleting its products."""

    category = get_category(
        db,
        business_id,
        category_id,
    )

    try:
        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="CATEGORY_DELETED",
            entity_type="Category",
            entity_id=category.id,
            details={
                "name": category.name,
                "description": category.description,
            },
            ip_address=ip_address,
        )

        category_repository.delete_category(
            db,
            category,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
