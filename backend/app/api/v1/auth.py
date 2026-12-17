
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    register_user,
    revoke_refresh_session,
    rotate_refresh_token,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    """Register a new user and issue authentication tokens."""

    result = register_user(
        db=db,
        full_name=payload.full_name,
        email=str(payload.email),
        password=payload.password,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user, token_pair = result

    return token_pair


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate a user using email and password."""

    token_pair = authenticate_user(
        db=db,
        email=str(payload.email),
        password=payload.password,
    )

    if token_pair is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return token_pair


@router.post(
    "/refresh",
    response_model=TokenResponse,
)
def refresh(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
):
    """Rotate a refresh token and issue a new token pair."""

    token_pair = rotate_refresh_token(
        db=db,
        raw_token=payload.refresh_token,
    )

    if token_pair is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    return token_pair


@router.post(
    "/logout",
    response_model=MessageResponse,
)
def logout(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
):
    """Revoke the refresh-token session."""

    revoke_refresh_session(
        db=db,
        raw_token=payload.refresh_token,
    )

    return {
        "message": "Successfully logged out."
    }


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    """Return the currently authenticated user's profile."""

    return current_user
