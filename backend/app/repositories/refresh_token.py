
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken


def create_refresh_token_record(
    db: Session,
    user_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
) -> RefreshToken:
    """Save a hashed refresh token in the database."""
    refresh_token = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    db.add(refresh_token)
    db.flush()

    return refresh_token



def get_refresh_token_by_hash(
    db: Session,
    token_hash: str,
) -> RefreshToken | None:
    """Find and lock a refresh-token record for safe rotation."""
    statement = (
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    )

    return db.scalar(statement)



def revoke_refresh_token(
    db: Session,
    refresh_token: RefreshToken,
) -> None:
    """Revoke an individual refresh token."""
    if refresh_token.revoked_at is None:
        refresh_token.revoked_at = datetime.now(timezone.utc)
        db.flush()


def revoke_all_user_refresh_tokens(
    db: Session,
    user_id: uuid.UUID,
) -> int:
    """Revoke all active refresh tokens belonging to a user."""
    now = datetime.now(timezone.utc)

    statement = (
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .values(revoked_at=now)
    )

    result = db.execute(statement)
    db.flush()

    return result.rowcount or 0
