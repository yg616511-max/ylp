"""
Bank Card API Tests
"""

from fastapi.testclient import TestClient


class TestCardsBind:
    """Test card binding."""

    def test_bind_card_success(self, client: TestClient, auth_headers):
        """Test successful card binding."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "4111111111111111",
                "cardholder_name": "Test User",
                "expiry_month": 12,
                "expiry_year": 2028,
                "card_type": "debit",
                "issuing_bank": "Test Bank",
                "is_default": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["card_type"] == "debit"
        assert data["last4"] == "1111"
        assert data["expiry_month"] == 12
        assert data["expiry_year"] == 2028
        assert data["is_default"] is True
        assert "card_number" not in data  # Full number not returned

    def test_bind_card_invalid_luhn(self, client: TestClient, auth_headers):
        """Test binding card with invalid Luhn check."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "4111111111111112",  # Invalid Luhn
                "expiry_month": 12,
                "expiry_year": 2028,
                "card_type": "debit",
            },
        )
        assert response.status_code == 422

    def test_bind_card_too_short(self, client: TestClient, auth_headers):
        """Test binding card with too short number."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "1234",
                "expiry_month": 12,
                "expiry_year": 2028,
                "card_type": "debit",
            },
        )
        assert response.status_code == 422

    def test_bind_card_expired(self, client: TestClient, auth_headers):
        """Test binding expired card."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "4111111111111111",
                "expiry_month": 1,
                "expiry_year": 2020,  # Expired
                "card_type": "debit",
            },
        )
        assert response.status_code == 422

    def test_bind_card_invalid_type(self, client: TestClient, auth_headers):
        """Test binding card with invalid type."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "4111111111111111",
                "expiry_month": 12,
                "expiry_year": 2028,
                "card_type": "invalid",
            },
        )
        assert response.status_code == 422

    def test_bind_duplicate_card(self, client: TestClient, auth_headers, test_card):
        """Test binding duplicate card (same last4 + expiry)."""
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "4111111111111111",  # Same last4 and expiry as test_card
                "expiry_month": test_card.expiry_month,
                "expiry_year": test_card.expiry_year,
                "card_type": "debit",
            },
        )
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

    def test_bind_card_max_limit(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test binding more than 10 cards."""
        from app.core.models import Card
        from app.core.utils.crypto import encrypt_sensitive, hash_card_number

        # Add 10 cards
        for i in range(10):
            card_num = f"4{i:015d}"  # Different last4 each time
            card = Card(
                user_id=test_user.id,
                card_number_encrypted=encrypt_sensitive(card_num),
                card_number_hash=hash_card_number(card_num),
                card_type="debit",
                last4=card_num[-4:],
                expiry_month=12,
                expiry_year=2028,
                status=True,
            )
            db_session.add(card)
        db_session.commit()

        # Try to add 11th
        response = client.post(
            "/cards/bind",
            headers=auth_headers,
            json={
                "card_number": "5555555555554444",
                "expiry_month": 12,
                "expiry_year": 2028,
                "card_type": "credit",
            },
        )
        assert response.status_code == 400
        assert "maximum" in response.json()["detail"].lower()


class TestCardsList:
    """Test listing cards."""

    def test_list_cards(self, client: TestClient, auth_headers, test_card):
        """Test listing user's cards."""
        response = client.get("/cards/list", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        assert data[0]["last4"] == "1111"

    def test_list_cards_include_inactive(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test listing cards including inactive."""
        from app.core.models import Card
        from app.core.utils.crypto import encrypt_sensitive, hash_card_number

        inactive_card = Card(
            user_id=test_user.id,
            card_number_encrypted=encrypt_sensitive("5555555555554444"),
            card_number_hash=hash_card_number("5555555555554444"),
            card_type="credit",
            last4="4444",
            expiry_month=12,
            expiry_year=2028,
            status=False,  # Inactive
        )
        db_session.add(inactive_card)
        db_session.commit()

        # Without include_inactive
        response = client.get("/cards/list", headers=auth_headers)
        active_count = len(response.json())

        # With include_inactive
        response = client.get("/cards/list?include_inactive=true", headers=auth_headers)
        all_count = len(response.json())

        assert all_count == active_count + 1


class TestCardsGet:
    """Test getting single card."""

    def test_get_card_success(self, client: TestClient, auth_headers, test_card):
        """Test getting card details."""
        response = client.get(f"/cards/{test_card.id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_card.id
        assert data["last4"] == "1111"

    def test_get_card_not_found(self, client: TestClient, auth_headers):
        """Test getting non-existent card."""
        response = client.get("/cards/99999", headers=auth_headers)
        assert response.status_code == 404


class TestCardsUpdate:
    """Test updating card."""

    def test_update_card_metadata(self, client: TestClient, auth_headers, test_card):
        """Test updating card metadata."""
        response = client.put(
            f"/cards/{test_card.id}",
            headers=auth_headers,
            json={
                "cardholder_name": "Updated Name",
                "issuing_bank": "New Bank",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cardholder_name"] == "Updated Name"
        assert data["issuing_bank"] == "New Bank"

    def test_update_card_set_default(
        self, client: TestClient, auth_headers, test_card, db_session, test_user
    ):
        """Test setting card as default."""
        from app.core.models import Card
        from app.core.utils.crypto import encrypt_sensitive, hash_card_number

        # Create another card
        card2 = Card(
            user_id=test_user.id,
            card_number_encrypted=encrypt_sensitive("5555555555554444"),
            card_number_hash=hash_card_number("5555555555554444"),
            card_type="credit",
            last4="4444",
            expiry_month=12,
            expiry_year=2028,
            is_default=True,  # This is currently default
            status=True,
        )
        db_session.add(card2)
        db_session.commit()

        # Set first card as default
        response = client.post(
            f"/cards/{test_card.id}/set-default",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["is_default"] is True


class TestCardsDelete:
    """Test deleting card."""

    def test_delete_card(self, client: TestClient, auth_headers, test_card):
        """Test soft deleting card."""
        response = client.delete(f"/cards/{test_card.id}", headers=auth_headers)
        assert response.status_code == 204

        # Verify card is inactive
        response = client.get(f"/cards/{test_card.id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["status"] is False

    def test_delete_card_not_found(self, client: TestClient, auth_headers):
        """Test deleting non-existent card."""
        response = client.delete("/cards/99999", headers=auth_headers)
        assert response.status_code == 404


class TestCardsVerify:
    """Test card verification."""

    def test_verify_card(self, client: TestClient, auth_headers, test_card):
        """Test card verification."""
        response = client.post(
            f"/cards/{test_card.id}/verify",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["verified"] is True
