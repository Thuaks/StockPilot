from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    get_refresh_token_expiry,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hashing():
    password = "StockPilot-Test-Password-2026"

    hashed_password = hash_password(password)

    assert hashed_password != password
    assert verify_password(password, hashed_password)


def test_wrong_password_is_rejected():
    hashed_password = hash_password("Correct-Password-123")

    assert not verify_password(
        "Wrong-Password-123",
        hashed_password,
    )


def test_access_token_creation_and_decoding():
    user_id = "test-user-123"

    token = create_access_token(user_id)
    payload = decode_access_token(token)

    assert token
    assert payload is not None
    assert payload["sub"] == user_id
    assert payload["type"] == "access"


def test_invalid_access_token_is_rejected():
    payload = decode_access_token("invalid-token")

    assert payload is None


def test_expired_access_token_is_rejected():
    token = create_access_token(
        "test-user-123",
        expires_delta=timedelta(seconds=-1),
    )

    assert decode_access_token(token) is None


def test_wrong_token_type_is_rejected():
    token = jwt.encode(
        {
            "sub": "test-user-123",
            "type": "refresh",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    assert decode_access_token(token) is None


def test_refresh_token_generation():
    token = create_refresh_token()

    assert isinstance(token, str)
    assert len(token) >= 64


def test_refresh_token_hashing():
    token = create_refresh_token()
    hashed_token = hash_refresh_token(token)

    assert len(hashed_token) == 64
    assert hashed_token != token
    assert hash_refresh_token(token) == hashed_token


def test_refresh_token_expiry_is_timezone_aware():
    expiry = get_refresh_token_expiry()

    assert expiry.tzinfo is not None