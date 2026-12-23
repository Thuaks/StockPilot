
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_refresh_token_expiry,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_token import (
    create_refresh_token_record,
    get_refresh_token_by_hash,
    revoke_all_user_refresh_tokens,
    revoke_refresh_token,
)
from app.repositories.user import (
    create_user,
    get_user_by_email,
)


USER_EMAIL_UNIQUE_INDEX = "ix_users_email"


def _is_duplicate_email_error(error: IntegrityError) -> bool:
    """Check whether PostgreSQL reports a users email uniqueness violation."""

    original_error = error.orig
    diagnostics = getattr(original_error, "diag", None)
    constraint_name = getattr(
        diagnostics,
        "constraint_name",
        None,
    )

    return constraint_name == USER_EMAIL_UNIQUE_INDEX


def _issue_token_pair(
    db: Session,
    user_id: uuid.UUID,
) -> dict[str, str]:
    """Create and persist a new access and refresh token pair."""

    raw_refresh_token = create_refresh_token()

    create_refresh_token_record(
        db=db,
        user_id=user_id,
        token_hash=hash_refresh_token(raw_refresh_token),
        expires_at=get_refresh_token_expiry(),
    )

    return {
        "access_token": create_access_token(str(user_id)),
        "refresh_token": raw_refresh_token,
        "token_type": "bearer",
    }


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
) -> tuple[User, dict[str, str]] | None:
    """
    Register a new user and create their initial session.

    Return None if the email is already registered.
    User creation and token persistence share one transaction.
    """

    try:
        normalized_email = email.strip().lower()

        existing_user = get_user_by_email(
            db,
            normalized_email,
        )

        if existing_user is not None:
            return None

        user = create_user(
            db=db,
            full_name=full_name,
            email=normalized_email,
            password_hash=hash_password(password),
        )

        token_pair = _issue_token_pair(db, user.id)

        db.commit()
        db.refresh(user)

        return user, token_pair

    except IntegrityError as error:
        db.rollback()

        if _is_duplicate_email_error(error):
            return None

        raise

    except Exception:
        db.rollback()
        raise


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> dict[str, str] | None:
    """
    Authenticate a user and create a new session.

    Return None for invalid credentials or inactive accounts.
    """

    try:
        user = get_user_by_email(
            db,
            email.strip().lower(),
        )

        if user is None:
            return None

        if not verify_password(password, user.password_hash):
            return None

        if not user.is_active:
            return None

        token_pair = _issue_token_pair(db, user.id)

        db.commit()
        return token_pair

    except Exception:
        db.rollback()
        raise


def create_token_pair(
    db: Session,
    user_id: uuid.UUID,
) -> dict[str, str] | None:
    """
    Create a new authenticated session.

    Return None if the user does not exist or is inactive.
    """

    try:
        user_statement = select(User).where(
            User.id == user_id
        )
        user = db.scalar(user_statement)

        if user is None or not user.is_active:
            db.rollback()
            return None

        token_pair = _issue_token_pair(db, user_id)

        db.commit()
        return token_pair

    except Exception:
        db.rollback()
        raise


def rotate_refresh_token(
    db: Session,
    raw_token: str,
) -> dict[str, str] | None:
    """
    Validate and rotate a refresh token.

    Return None when the token is invalid, expired,
    revoked, or belongs to an inactive user.
    """

    token_hash = hash_refresh_token(raw_token)

    try:
        stored_token = get_refresh_token_by_hash(
            db,
            token_hash,
        )

        if stored_token is None:
            db.rollback()
            return None

        if stored_token.revoked_at is not None:
            revoke_all_user_refresh_tokens(
                db,
                stored_token.user_id,
            )
            db.commit()
            return None

        now = datetime.now(timezone.utc)

        if stored_token.expires_at <= now:
            revoke_refresh_token(db, stored_token)
            db.commit()
            return None

        user_statement = select(User).where(
            User.id == stored_token.user_id
        )
        user = db.scalar(user_statement)

        if user is None or not user.is_active:
            revoke_refresh_token(db, stored_token)
            db.commit()
            return None

        revoke_refresh_token(db, stored_token)

        token_pair = _issue_token_pair(
            db,
            stored_token.user_id,
        )

        db.commit()
        return token_pair

    except Exception:
        db.rollback()
        raise


def revoke_refresh_session(
    db: Session,
    raw_token: str,
) -> None:
    """Revoke a refresh-token session during logout."""

    try:
        stored_token = get_refresh_token_by_hash(
            db,
            hash_refresh_token(raw_token),
        )

        if stored_token is not None:
            revoke_refresh_token(db, stored_token)

        db.commit()

    except Exception:
        db.rollback()
        raise


def revoke_all_user_sessions(
    db: Session,
    user_id: uuid.UUID,
) -> int:
    """Revoke every active refresh-token session for a user."""

    try:
        revoked_count = revoke_all_user_refresh_tokens(
            db,
            user_id,
        )

        db.commit()
        return revoked_count

    except Exception:
        db.rollback()
        raise
