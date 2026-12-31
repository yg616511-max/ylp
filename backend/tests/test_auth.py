"""
Authentication API Tests
"""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class TestAuthRegister:
    """Test user registration."""

    def test_register_success(self, client: TestClient):
        """Test successful registration."""
        response = client.post(
            "/auth/register",
            json={
                "username": "newuser",
                "email": "newuser@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "newuser"
        assert data["user"]["email"] == "newuser@example.com"

    def test_register_duplicate_username(self, client: TestClient, test_user):
        """Test registration with duplicate username."""
        response = client.post(
            "/auth/register",
            json={
                "username": test_user.username,
                "email": "different@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()

    def test_register_duplicate_email(self, client: TestClient, test_user):
        """Test registration with duplicate email."""
        response = client.post(
            "/auth/register",
            json={
                "username": "differentuser",
                "email": test_user.email,
                "password": "securepassword123",
            },
        )
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()

    def test_register_invalid_username(self, client: TestClient):
        """Test registration with invalid username."""
        response = client.post(
            "/auth/register",
            json={
                "username": "ab",  # Too short
                "email": "test@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 422

    def test_register_weak_password(self, client: TestClient):
        """Test registration with weak password."""
        response = client.post(
            "/auth/register",
            json={
                "username": "validuser",
                "email": "test@example.com",
                "password": "123",  # Too short
            },
        )
        assert response.status_code == 422

    def test_register_invalid_email(self, client: TestClient):
        """Test registration with invalid email."""
        response = client.post(
            "/auth/register",
            json={
                "username": "validuser",
                "email": "not-an-email",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 422


class TestAuthLogin:
    """Test user login."""

    def test_login_with_username(self, client: TestClient, test_user):
        """Test login with username."""
        response = client.post(
            "/auth/login",
            data={"username": test_user.username, "password": "testpassword123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["id"] == test_user.id

    def test_login_with_email(self, client: TestClient, test_user):
        """Test login with email."""
        response = client.post(
            "/auth/login",
            data={"username": test_user.email, "password": "testpassword123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    def test_login_wrong_password(self, client: TestClient, test_user):
        """Test login with wrong password."""
        response = client.post(
            "/auth/login",
            data={"username": test_user.username, "password": "wrongpassword"},
        )
        assert response.status_code == 401
        assert "incorrect" in response.json()["detail"].lower()

    def test_login_nonexistent_user(self, client: TestClient):
        """Test login with nonexistent user."""
        response = client.post(
            "/auth/login",
            data={"username": "nonexistent", "password": "anypassword"},
        )
        assert response.status_code == 401

    def test_login_inactive_user(self, client: TestClient, test_user_inactive):
        """Test login with inactive user."""
        response = client.post(
            "/auth/login",
            data={
                "username": test_user_inactive.username,
                "password": "testpassword123",
            },
        )
        assert response.status_code == 401
        assert "disabled" in response.json()["detail"].lower()


class TestAuthMe:
    """Test get current user."""

    def test_get_me_success(self, client: TestClient, auth_headers):
        """Test getting current user profile."""
        response = client.get("/auth/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "username" in data
        assert "email" in data

    def test_get_me_unauthorized(self, client: TestClient):
        """Test getting current user without token."""
        response = client.get("/auth/me")
        assert response.status_code == 401

    def test_get_me_invalid_token(self, client: TestClient):
        """Test getting current user with invalid token."""
        response = client.get(
            "/auth/me", headers={"Authorization": "Bearer invalid_token"}
        )
        assert response.status_code == 401


class TestAuthRefresh:
    """Test token refresh."""

    def test_refresh_success(self, client: TestClient, auth_headers):
        """Test refreshing access token."""
        response = client.post("/auth/refresh", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_refresh_unauthorized(self, client: TestClient):
        """Test refresh without token."""
        response = client.post("/auth/refresh")
        assert response.status_code == 401


class TestAuthLogout:
    """Test logout."""

    def test_logout_success(self, client: TestClient, auth_headers):
        """Test logout."""
        response = client.post("/auth/logout", headers=auth_headers)
        assert response.status_code == 200
        assert "successfully" in response.json()["message"].lower()


class TestAuthChangePassword:
    """Test password change."""

    def test_change_password_success(self, client: TestClient, auth_headers):
        """Test changing password."""
        response = client.post(
            "/auth/change-password",
            headers=auth_headers,
            json={
                "current_password": "testpassword123",
                "new_password": "newsecurepassword123",
            },
        )
        assert response.status_code == 200
        assert "success" in response.json()["message"].lower()

    def test_change_password_wrong_current(self, client: TestClient, auth_headers):
        """Test changing password with wrong current password."""
        response = client.post(
            "/auth/change-password",
            headers=auth_headers,
            json={
                "current_password": "wrongpassword",
                "new_password": "newsecurepassword123",
            },
        )
        assert response.status_code == 400
        assert "incorrect" in response.json()["detail"].lower()

    def test_change_password_same_as_current(self, client: TestClient, auth_headers):
        """Test changing password to same as current."""
        response = client.post(
            "/auth/change-password",
            headers=auth_headers,
            json={
                "current_password": "testpassword123",
                "new_password": "testpassword123",
            },
        )
        assert response.status_code == 400
        assert "different" in response.json()["detail"].lower()

    def test_change_password_too_short(self, client: TestClient, auth_headers):
        """Test changing password to too short."""
        response = client.post(
            "/auth/change-password",
            headers=auth_headers,
            json={
                "current_password": "testpassword123",
                "new_password": "123",
            },
        )
        assert response.status_code == 422


class TestAuthUpdateProfile:
    """Test profile update."""

    def test_update_profile_email(self, client: TestClient, auth_headers):
        """Test updating email."""
        response = client.patch(
            "/auth/me",
            headers=auth_headers,
            json={"email": "newemail@example.com"},
        )
        assert response.status_code == 200
        assert response.json()["email"] == "newemail@example.com"

    def test_update_profile_duplicate_email(
        self, client: TestClient, auth_headers, test_user, db_session: Session
    ):
        """Test updating to duplicate email."""
        # Create another user with a different email
        from app.core.models import User
        from app.core.security import get_password_hash

        other_user = User(
            username="otheruser",
            email="other@example.com",
            password_hash=get_password_hash("testpassword123"),
            is_active=True,
            is_verified=True,
        )
        db_session.add(other_user)
        db_session.commit()
        db_session.refresh(other_user)

        # Try to update current user's email to other user's email
        response = client.patch(
            "/auth/me",
            headers=auth_headers,
            json={"email": other_user.email},
        )
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
