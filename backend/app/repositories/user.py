
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def get_user_by_email(
    db: Session,
    email: str,
) -> User | None:
    """Retrieve a user using their normalized email address."""

    statement = select(User).where(
        User.email == email.strip().lower()
    )

    return db.scalar(statement)


def get_user_by_id(
    db: Session,
    user_id,
) -> User | None:
    """Retrieve a user using their ID."""

    statement = select(User).where(
        User.id == user_id
    )

    return db.scalar(statement)


def create_user(
    db: Session,
    full_name: str,
    email: str,
    password_hash: str,
) -> User:
    """Create and persist a new user."""

    user = User(
        full_name=full_name.strip(),
        email=email.strip().lower(),
        password_hash=password_hash,
    )

    db.add(user)
    db.flush()

    return user
