
def register_test_user(client):
    """Register a test user and return the response data."""

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Thuku",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 201

    return response.json()


def test_api_user_registration(client):
    data = register_test_user(client)

    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"


def test_api_duplicate_registration_is_rejected(client):
    payload = {
        "full_name": "Alex Thuku",
        "email": "alex@example.com",
        "password": "StrongPassword123!",
    }

    first_response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    second_response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_api_login(client):
    register_test_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"


def test_api_login_with_wrong_password(client):
    register_test_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_api_get_authenticated_user(client):
    registration = register_test_user(client)

    access_token = registration["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {access_token}",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["full_name"] == "Alex Thuku"
    assert data["email"] == "alex@example.com"
    assert data["is_active"] is True
    assert "password_hash" not in data


def test_api_get_user_without_token_is_rejected(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_api_refresh_token_rotation(client):
    registration = register_test_user(client)

    old_refresh_token = registration["refresh_token"]

    response = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": old_refresh_token,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["refresh_token"]
    assert data["refresh_token"] != old_refresh_token
    assert data["token_type"] == "bearer"


def test_api_reused_refresh_token_is_rejected(client):
    registration = register_test_user(client)

    old_refresh_token = registration["refresh_token"]

    first_response = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": old_refresh_token,
        },
    )

    assert first_response.status_code == 200

    second_response = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": old_refresh_token,
        },
    )

    assert second_response.status_code == 401


def test_api_logout_revokes_refresh_token(client):
    registration = register_test_user(client)

    refresh_token = registration["refresh_token"]

    logout_response = client.post(
        "/api/v1/auth/logout",
        json={
            "refresh_token": refresh_token,
        },
    )

    assert logout_response.status_code == 200
    assert logout_response.json()["message"] == "Successfully logged out."

    refresh_response = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": refresh_token,
        },
    )

    assert refresh_response.status_code == 401


def test_api_invalid_refresh_token_is_rejected(client):
    response = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": "invalid-refresh-token",
        },
    )

    assert response.status_code == 401
