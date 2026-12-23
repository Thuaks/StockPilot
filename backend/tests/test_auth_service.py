
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.security import hash_refresh_token
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.refresh_token import create_refresh_token_record
from app.services import auth_service
from app.services.auth_service import (
    create_token_pair,
    revoke_all_user_sessions,
    revoke_refresh_session,
    rotate_refresh_token,
)


def create_test_user(db_session, is_active=True):
    """Create a test user in the database."""
    user = User(
        full_name="StockPilot Test User",
        email="test@example.com",
        password_hash="test-password-hash",
        is_active=is_active,
    )

    db_session.add(user)
    db_session.flush()

    return user


def test_create_token_pair(db_session):
    user = create_test_user(db_session)

    token_pair = create_token_pair(db_session, user.id)

    assert token_pair is not None
    assert token_pair["access_token"]
    assert token_pair["refresh_token"]
    assert token_pair["token_type"] == "bearer"

    stored_token = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id
        )
    )

    assert stored_token is not None
    assert stored_token.token_hash == hash_refresh_token(
        token_pair["refresh_token"]
    )
    assert stored_token.revoked_at is None


def test_inactive_user_cannot_create_token_pair(db_session):
    user = create_test_user(db_session, is_active=False)

    token_pair = create_token_pair(db_session, user.id)

    assert token_pair is None

    stored_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id
        )
    ).all()

    assert len(stored_tokens) == 0


def test_nonexistent_user_cannot_create_token_pair(db_session):
    token_pair = create_token_pair(
        db_session,
        uuid.uuid4(),
    )

    assert token_pair is None


def test_refresh_token_rotation(db_session):
    user = create_test_user(db_session)

    original_pair = create_token_pair(db_session, user.id)

    new_pair = rotate_refresh_token(
        db_session,
        original_pair["refresh_token"],
    )

    assert new_pair is not None
    assert new_pair["refresh_token"] != original_pair["refresh_token"]

    original_record = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash
            == hash_refresh_token(original_pair["refresh_token"])
        )
    )

    assert original_record.revoked_at is not None


def test_reused_refresh_token_revokes_active_sessions(db_session):
    user = create_test_user(db_session)

    original_pair = create_token_pair(db_session, user.id)

    rotated_pair = rotate_refresh_token(
        db_session,
        original_pair["refresh_token"],
    )

    assert rotated_pair is not None

    replay_result = rotate_refresh_token(
        db_session,
        original_pair["refresh_token"],
    )

    assert replay_result is None

    active_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()

    assert len(active_tokens) == 0


def test_replay_revokes_all_user_sessions(
    db_session,
):
    user = create_test_user(db_session)

    first_pair = create_token_pair(db_session, user.id)
    second_pair = create_token_pair(db_session, user.id)

    rotated_pair = rotate_refresh_token(
        db_session,
        first_pair["refresh_token"],
    )

    assert rotated_pair is not None

    replay_result = rotate_refresh_token(
        db_session,
        first_pair["refresh_token"],
    )

    assert replay_result is None

    active_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()

    assert len(active_tokens) == 0

    all_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id
        )
    ).all()

    assert len(all_tokens) == 3
    assert all(token.revoked_at is not None for token in all_tokens)


def test_refresh_rotation_rolls_back_if_replacement_creation_fails(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session)

    original_pair = create_token_pair(db_session, user.id)
    original_token_hash = hash_refresh_token(
        original_pair["refresh_token"]
    )

    def fail_token_pair_creation(db, user_id):
        raise RuntimeError("Simulated token creation failure.")

    monkeypatch.setattr(
        auth_service,
        "_issue_token_pair",
        fail_token_pair_creation,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated token creation failure",
    ):
        rotate_refresh_token(
            db_session,
            original_pair["refresh_token"],
        )

    db_session.expire_all()

    original_record = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == original_token_hash
        )
    )

    assert original_record is not None
    assert original_record.revoked_at is None

    user_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id
        )
    ).all()

    assert len(user_tokens) == 1


def test_logout_revokes_refresh_session(db_session):
    user = create_test_user(db_session)

    token_pair = create_token_pair(db_session, user.id)

    revoke_refresh_session(
        db_session,
        token_pair["refresh_token"],
    )

    stored_token = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash
            == hash_refresh_token(token_pair["refresh_token"])
        )
    )

    assert stored_token is not None
    assert stored_token.revoked_at is not None


def test_revoke_all_user_sessions(db_session):
    user = create_test_user(db_session)

    create_token_pair(db_session, user.id)
    create_token_pair(db_session, user.id)

    revoked_count = revoke_all_user_sessions(
        db_session,
        user.id,
    )

    assert revoked_count == 2

    active_tokens = db_session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()

    assert len(active_tokens) == 0


def test_inactive_user_cannot_rotate_refresh_token(db_session):
    user = create_test_user(db_session, is_active=False)
    raw_token = "inactive-user-refresh-token"

    create_refresh_token_record(
        db=db_session,
        user_id=user.id,
        token_hash=hash_refresh_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.commit()

    result = rotate_refresh_token(db_session, raw_token)

    assert result is None

    stored_token = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(raw_token)
        )
    )

    assert stored_token.revoked_at is not None


def test_expired_refresh_token_is_rejected(db_session):
    user = create_test_user(db_session)
    expired_token = "expired-test-refresh-token"

    create_refresh_token_record(
        db=db_session,
        user_id=user.id,
        token_hash=hash_refresh_token(expired_token),
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )

    db_session.commit()

    result = rotate_refresh_token(db_session, expired_token)

    assert result is None

    stored_token = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(expired_token)
        )
    )

    assert stored_token.revoked_at is not None
