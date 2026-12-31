"""
Crypto Order API Tests
"""

from fastapi.testclient import TestClient


class TestCryptoOrdersCreate:
    """Test creating crypto orders."""

    def test_create_order_with_card(self, client: TestClient, auth_headers, test_card):
        """Test creating crypto order with card payment."""
        response = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "100.00",
                "payment_method": "card",
                "payment_method_id": test_card.id,
                "exchange": "binance",
                "symbol": "USDT/USDT",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["total_usdt"] == 100.0
        assert data["status"] == "CREATED"
        assert data["exchange"] == "binance"
        assert data["side"] == "BUY"
        assert data["idempotency_key"] is not None

    def test_create_order_with_wallet(
        self, client: TestClient, auth_headers, test_wallet
    ):
        """Test creating crypto order with wallet payment."""
        response = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "50.00",
                "payment_method": "wallet",
                "payment_method_id": test_wallet.id,
                "exchange": "huobi",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["total_usdt"] == 50.0
        assert data["exchange"] == "huobi"

    def test_create_order_idempotency(
        self, client: TestClient, auth_headers, test_card
    ):
        """Test idempotent order creation."""
        idempotency_key = "test_idem_unique_123"

        # First request
        response1 = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "100.00",
                "payment_method": "card",
                "payment_method_id": test_card.id,
                "idempotency_key": idempotency_key,
            },
        )
        assert response1.status_code == 201
        order_id_1 = response1.json()["id"]

        # Second request with same key
        response2 = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "100.00",
                "payment_method": "card",
                "payment_method_id": test_card.id,
                "idempotency_key": idempotency_key,
            },
        )
        assert response2.status_code == 409
        assert "already exists" in response2.json()["detail"].lower()
        assert str(order_id_1) in response2.json()["detail"]

    def test_create_order_invalid_amount(
        self, client: TestClient, auth_headers, test_card
    ):
        """Test creating order with invalid amount."""
        response = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "0",
                "payment_method": "card",
                "payment_method_id": test_card.id,
            },
        )
        assert response.status_code == 422

    def test_create_order_invalid_payment_method(
        self, client: TestClient, auth_headers, test_card
    ):
        """Test creating order with invalid payment method."""
        response = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "100.00",
                "payment_method": "invalid",
                "payment_method_id": test_card.id,
            },
        )
        assert response.status_code == 422

    def test_create_order_nonexistent_card(self, client: TestClient, auth_headers):
        """Test creating order with non-existent card."""
        response = client.post(
            "/crypto/orders",
            headers=auth_headers,
            json={
                "total_usdt": "100.00",
                "payment_method": "card",
                "payment_method_id": 99999,
            },
        )
        assert response.status_code == 404


class TestCryptoOrdersList:
    """Test listing crypto orders."""

    def test_list_orders(self, client: TestClient, auth_headers, test_crypto_order):
        """Test listing user's crypto orders."""
        response = client.get("/crypto/orders", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "orders" in data
        assert "total" in data
        assert isinstance(data["orders"], list)
        assert len(data["orders"]) >= 1
        assert data["total"] >= 1

    def test_list_orders_filter_by_status(
        self, client: TestClient, auth_headers, test_crypto_order
    ):
        """Test filtering orders by status."""
        response = client.get("/crypto/orders?status=CREATED", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "orders" in data
        assert all(o["status"] == "CREATED" for o in data["orders"])

    def test_list_orders_filter_by_exchange(
        self, client: TestClient, auth_headers, test_crypto_order
    ):
        """Test filtering orders by exchange."""
        response = client.get("/crypto/orders?exchange=binance", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "orders" in data
        assert all(o["exchange"] == "binance" for o in data["orders"])

    def test_list_orders_pagination(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test order pagination."""
        from app.core.models import CryptoOrder

        # Create multiple orders
        for i in range(5):
            order = CryptoOrder(
                user_id=test_user.id,
                total_usdt=10.0 + i,
                status="CREATED",
                exchange="binance",
                symbol="USDT/USDT",
                idempotency_key=f"test_page_{i}",
            )
            db_session.add(order)
        db_session.commit()

        # Page 1
        response = client.get("/crypto/orders?limit=2&offset=0", headers=auth_headers)
        assert response.status_code == 200
        page1 = response.json()
        assert len(page1["orders"]) == 2

        # Page 2
        response = client.get("/crypto/orders?limit=2&offset=2", headers=auth_headers)
        page2 = response.json()
        assert len(page2["orders"]) == 2


class TestCryptoOrdersGet:
    """Test getting single crypto order."""

    def test_get_order(self, client: TestClient, auth_headers, test_crypto_order):
        """Test getting order details."""
        response = client.get(
            f"/crypto/orders/{test_crypto_order.id}", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_crypto_order.id
        assert data["total_usdt"] == float(test_crypto_order.total_usdt)

    def test_get_order_not_found(self, client: TestClient, auth_headers):
        """Test getting non-existent order."""
        response = client.get("/crypto/orders/99999", headers=auth_headers)
        assert response.status_code == 404


class TestCryptoOrdersRetry:
    """Test retrying crypto orders."""

    def test_retry_failed_order(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test retrying a failed order."""
        from app.core.models import CryptoOrder

        failed_order = CryptoOrder(
            user_id=test_user.id,
            total_usdt=100.0,
            status="failed",
            exchange="binance",
            symbol="USDT/USDT",
            idempotency_key="test_retry_failed",
            error_message="Insufficient balance",
        )
        db_session.add(failed_order)
        db_session.commit()

        response = client.post(
            f"/crypto/orders/{failed_order.id}/retry",
            headers=auth_headers,
            json={"force": False},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "CREATED"
        assert response.json()["retry_count"] == 1

    def test_retry_non_retryable_order(
        self, client: TestClient, auth_headers, test_crypto_order
    ):
        """Test retrying a non-retryable order without force."""
        response = client.post(
            f"/crypto/orders/{test_crypto_order.id}/retry",
            headers=auth_headers,
            json={"force": False},
        )
        assert response.status_code == 400
        assert "not retryable" in response.json()["detail"].lower()

    def test_retry_with_force(
        self, client: TestClient, auth_headers, test_crypto_order
    ):
        """Test retrying with force=true."""
        response = client.post(
            f"/crypto/orders/{test_crypto_order.id}/retry",
            headers=auth_headers,
            json={"force": True},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "CREATED"


class TestCryptoOrdersCancel:
    """Test cancelling crypto orders."""

    def test_cancel_creatable_order(
        self, client: TestClient, auth_headers, test_crypto_order
    ):
        """Test cancelling a CREATED order."""
        response = client.post(
            f"/crypto/orders/{test_crypto_order.id}/cancel",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["status"] == "CANCELLED"

    def test_cancel_non_cancellable_order(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test cancelling a FILLED order (should fail)."""
        from app.core.models import CryptoOrder

        filled_order = CryptoOrder(
            user_id=test_user.id,
            total_usdt=100.0,
            status="filled",
            exchange="binance",
            symbol="USDT/USDT",
            idempotency_key="test_cancel_filled",
            executed_qty=100.0,
        )
        db_session.add(filled_order)
        db_session.commit()

        response = client.post(
            f"/crypto/orders/{filled_order.id}/cancel",
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "cannot be cancelled" in response.json()["detail"].lower()


class TestCryptoOrdersAudit:
    """Test order audit trail."""

    def test_get_audit_trail(self, client: TestClient, auth_headers, test_crypto_order):
        """Test getting audit trail for order."""
        response = client.get(
            f"/crypto/orders/{test_crypto_order.id}/audit",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        # Should have at least the initial CREATED log
        assert len(data) >= 1
        assert data[0]["from_state"] is None
        assert data[0]["to_state"] == "CREATED"
