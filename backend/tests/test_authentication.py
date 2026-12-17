
from sqlalchemy import select

from app.core.security import verify_password
from app.models.refresh_token import RefreshToken
from app.models.user import User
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
    user = User(
        full_name="Inactive User",
        email="inactive@example.com",
        password_hash="",
        is_active=False,
    )

    from app.core.security import hash_password

    user.password_hash = hash_password("StrongPassword123!")

    db_session.add(user)
    db_session.flush()

    result = authenticate_user(
        db=db_session,
        email="inactive@example.com",
        password="StrongPassword123!",
    )

    assert result is None
