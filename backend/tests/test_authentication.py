
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import verify_password
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services import auth_service
from app.services.auth_service import (
    authenticate_user,
    register_user,
)


def test_user_registration(db_session):
    user, token_pair = register_user(
        db=db_session,
        full_name="Alex Thuku",
        email="ALEX@example.com",
        password="StrongPassword123!",
    )

    assert user is not None
    assert user.full_name == "Alex Thuku"
    assert user.email == "alex@example.com"
    assert verify_password(
        "StrongPassword123!",
        user.password_hash,
    )

    assert token_pair["access_token"]
    assert token_pair["refresh_token"]
    assert token_pair["token_type"] == "bearer"

    stored_token = db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id
        )
    )

    assert stored_token is not None


def test_duplicate_email_registration_is_rejected(db_session):
    register_user(
        db=db_session,
        full_name="First User",
        email="alex@example.com",
        password="StrongPassword123!",
    )

    result = register_user(
        db=db_session,
        full_name="Second User",
        email="ALEX@example.com",
        password="AnotherPassword123!",
    )

    assert result is None

    users = db_session.scalars(
        select(User).where(
            User.email == "alex@example.com"
        )
    ).all()

    assert len(users) == 1


def test_concurrent_duplicate_email_violation_is_handled(
    db_session,
    monkeypatch,
):
    error = IntegrityError(
        "INSERT INTO users",
        {},
        SimpleNamespace(
            diag=SimpleNamespace(
                constraint_name="ix_users_email",
            )
        ),
    )

    def raise_duplicate_email(*args, **kwargs):
        raise error

    monkeypatch.setattr(
        auth_service,
        "create_user",
        raise_duplicate_email,
    )

    result = register_user(
        db=db_session,
        full_name="Second User",
        email="alex@example.com",
        password="StrongPassword123!",
    )

    assert result is None


def test_unrelated_integrity_error_is_reraised(
    db_session,
    monkeypatch,
):
    error = IntegrityError(
        "INSERT INTO refresh_tokens",
        {},
        SimpleNamespace(
            diag=SimpleNamespace(
                constraint_name="some_other_constraint",
            )
        ),
    )

    def raise_integrity_error(*args, **kwargs):
        raise error

    monkeypatch.setattr(
        auth_service,
        "_issue_token_pair",
        raise_integrity_error,
    )

    with pytest.raises(IntegrityError) as exc_info:
        register_user(
            db=db_session,
            full_name="New User",
            email="newuser@example.com",
            password="StrongPassword123!",
        )

    assert exc_info.value is error

    user = db_session.scalar(
        select(User).where(
            User.email == "newuser@example.com"
        )
    )

    assert user is None


def test_user_login_with_correct_credentials(db_session):
    register_user(
        db=db_session,
        full_name="Alex Thuku",
        email="alex@example.com",
        password="StrongPassword123!",
    )

    token_pair = authenticate_user(
        db=db_session,
        email="ALEX@example.com",
        password="StrongPassword123!",
    )

    assert token_pair is not None
    assert token_pair["access_token"]
    assert token_pair["refresh_token"]
    assert token_pair["token_type"] == "bearer"


def test_user_login_with_wrong_password_is_rejected(db_session):
    register_user(
        db=db_session,
        full_name="Alex Thuku",
        email="alex@example.com",
        password="StrongPassword123!",
    )

    result = authenticate_user(
        db=db_session,
        email="alex@example.com",
        password="WrongPassword123!",
    )

    assert result is None


def test_inactive_user_cannot_login(db_session):
    from app.core.security import hash_password

    user = User(
        full_name="Inactive User",
        email="inactive@example.com",
        password_hash=hash_password("StrongPassword123!"),
        is_active=False,
    )

    db_session.add(user)
    db_session.flush()

    result = authenticate_user(
        db=db_session,
        email="inactive@example.com",
        password="StrongPassword123!",
    )

    assert result is None
