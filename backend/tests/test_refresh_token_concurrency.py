
import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.auth_service import (
    create_token_pair,
    rotate_refresh_token,
)


def test_concurrent_refresh_requests_are_serialized(test_engine):
    """
    Verify that concurrent refresh requests cannot both
    successfully rotate the same refresh token.
    """

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    user_id = None

    try:
        # Create a user and initial refresh-token session.
        with TestingSessionLocal() as db:
            user = User(
                full_name="Concurrency Test User",
                email="refresh-concurrency@example.com",
                password_hash="test-password-hash",
                is_active=True,
            )

            db.add(user)
            db.flush()

            user_id = user.id

            initial_pair = create_token_pair(db, user_id)
            assert initial_pair is not None

            original_refresh_token = initial_pair["refresh_token"]

        # Each worker gets its own database session.
        barrier = threading.Barrier(2)

        def refresh_token():
            with TestingSessionLocal() as db:
                try:
                    barrier.wait(timeout=10)

                    return rotate_refresh_token(
                        db,
                        original_refresh_token,
                    )
                except Exception:
                    db.rollback()
                    raise

        with ThreadPoolExecutor(max_workers=2) as executor:
            first_future = executor.submit(refresh_token)
            second_future = executor.submit(refresh_token)

            first_result = first_future.result(timeout=20)
            second_result = second_future.result(timeout=20)

        successful_results = [
            result
            for result in (first_result, second_result)
            if result is not None
        ]

        rejected_results = [
            result
            for result in (first_result, second_result)
            if result is None
        ]

        assert len(successful_results) == 1
        assert len(rejected_results) == 1

        # Replay detection should revoke all active sessions.
        with TestingSessionLocal() as db:
            active_tokens = db.scalars(
                select(RefreshToken).where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.revoked_at.is_(None),
                )
            ).all()

            assert len(active_tokens) == 0

        # The original token must also be revoked.
        with TestingSessionLocal() as db:
            from app.core.security import hash_refresh_token

            original_record = db.scalar(
                select(RefreshToken).where(
                    RefreshToken.token_hash
                    == hash_refresh_token(original_refresh_token)
                )
            )

            assert original_record is not None
            assert original_record.revoked_at is not None

    finally:
        if user_id is not None:
            with TestingSessionLocal() as db:
                db.query(RefreshToken).filter(
                    RefreshToken.user_id == user_id
                ).delete(synchronize_session=False)

                db.query(User).filter(
                    User.id == user_id
                ).delete(synchronize_session=False)

                db.commit()
