"""
Digital Wallet API Tests
"""

from fastapi.testclient import TestClient


class TestWalletsBind:
    """Test wallet binding."""

    def test_bind_wechat_wallet(self, client: TestClient, auth_headers):
        """Test binding WeChat Pay wallet."""
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "wechat",
                "provider_user_id": "oTestOpenId123456789",
                "alias": "My WeChat Pay",
                "is_default": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["provider"] == "wechat"
        assert data["alias"] == "My WeChat Pay"
        assert data["is_default"] is True
        assert "provider_user_id" not in data  # Encrypted ID not returned

    def test_bind_alipay_wallet(self, client: TestClient, auth_headers):
        """Test binding Alipay wallet."""
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "alipay",
                "provider_user_id": "2088102112345678",
                "alias": "My Alipay",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["provider"] == "alipay"

    def test_bind_unionpay_wallet(self, client: TestClient, auth_headers):
        """Test binding UnionPay wallet."""
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "unionpay",
                "provider_user_id": "UP1234567890123456",
                "alias": "My UnionPay",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["provider"] == "unionpay"

    def test_bind_invalid_provider(self, client: TestClient, auth_headers):
        """Test binding with invalid provider."""
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "invalid",
                "provider_user_id": "test123",
            },
        )
        assert response.status_code == 422

    def test_bind_duplicate_wallet(self, client: TestClient, auth_headers, test_wallet):
        """Test binding duplicate wallet."""
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "wechat",
                "provider_user_id": "oTestOpenId123",  # Same as test_wallet
            },
        )
        assert response.status_code == 400
        assert "already bound" in response.json()["detail"].lower()

    def test_bind_max_wallets_per_provider(
        self, client: TestClient, auth_headers, db_session, test_user
    ):
        """Test binding more than 3 wallets per provider."""
        from app.core.models import Wallet
        from app.core.utils.crypto import encrypt_sensitive, hash_provider_user_id

        # Add 3 wechat wallets
        for i in range(3):
            wallet = Wallet(
                user_id=test_user.id,
                provider="wechat",
                provider_user_id_hash=hash_provider_user_id("wechat", f"oTest{i}"),
                provider_user_id_encrypted=encrypt_sensitive(f"oTest{i}"),
                status=True,
            )
            db_session.add(wallet)
        db_session.commit()

        # Try to add 4th
        response = client.post(
            "/wallets/bind",
            headers=auth_headers,
            json={
                "provider": "wechat",
                "provider_user_id": "oTestNew123",
            },
        )
        assert response.status_code == 400
        assert "maximum" in response.json()["detail"].lower()


class TestWalletsList:
    """Test listing wallets."""

    def test_list_wallets(self, client: TestClient, auth_headers, test_wallet):
        """Test listing user's wallets."""
        response = client.get("/wallets/list", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        assert data[0]["provider"] == "wechat"

    def test_list_wallets_filter_by_provider(
        self, client: TestClient, auth_headers, test_wallet, db_session, test_user
    ):
        """Test filtering wallets by provider."""
        from app.core.models import Wallet
        from app.core.utils.crypto import encrypt_sensitive, hash_provider_user_id

        # Add Alipay wallet
        alipay = Wallet(
            user_id=test_user.id,
            provider="alipay",
            provider_user_id_hash=hash_provider_user_id("alipay", "2088102112345678"),
            provider_user_id_encrypted=encrypt_sensitive("2088102112345678"),
            status=True,
        )
        db_session.add(alipay)
        db_session.commit()

        # Filter by wechat
        response = client.get("/wallets/list?provider=wechat", headers=auth_headers)
        wechat_wallets = response.json()
        assert all(w["provider"] == "wechat" for w in wechat_wallets)

        # Filter by alipay
        response = client.get("/wallets/list?provider=alipay", headers=auth_headers)
        alipay_wallets = response.json()
        assert all(w["provider"] == "alipay" for w in alipay_wallets)


class TestWalletsGet:
    """Test getting single wallet."""

    def test_get_wallet(self, client: TestClient, auth_headers, test_wallet):
        """Test getting wallet details."""
        response = client.get(f"/wallets/{test_wallet.id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_wallet.id
        assert data["provider"] == "wechat"


class TestWalletsUpdate:
    """Test updating wallet."""

    def test_update_wallet_alias(self, client: TestClient, auth_headers, test_wallet):
        """Test updating wallet alias."""
        response = client.put(
            f"/wallets/{test_wallet.id}",
            headers=auth_headers,
            json={"alias": "Updated Alias"},
        )
        assert response.status_code == 200
        assert response.json()["alias"] == "Updated Alias"

    def test_update_wallet_set_default(
        self, client: TestClient, auth_headers, test_wallet, db_session, test_user
    ):
        """Test setting wallet as default for provider."""
        from app.core.models import Wallet
        from app.core.utils.crypto import encrypt_sensitive, hash_provider_user_id

        # Create another wallet of same provider
        wallet2 = Wallet(
            user_id=test_user.id,
            provider="wechat",
            provider_user_id_hash=hash_provider_user_id("wechat", "oTestAnother123"),
            provider_user_id_encrypted=encrypt_sensitive("oTestAnother123"),
            is_default=True,
            status=True,
        )
        db_session.add(wallet2)
        db_session.commit()

        # Set first wallet as default
        response = client.post(
            f"/wallets/{test_wallet.id}/set-default",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["is_default"] is True


class TestWalletsDelete:
    """Test deleting wallet."""

    def test_delete_wallet(self, client: TestClient, auth_headers, test_wallet):
        """Test soft deleting wallet."""
        response = client.delete(f"/wallets/{test_wallet.id}", headers=auth_headers)
        assert response.status_code == 204

        # Verify wallet is inactive
        response = client.get(f"/wallets/{test_wallet.id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["status"] is False


class TestWalletsVerify:
    """Test wallet verification."""

    def test_verify_wallet(self, client: TestClient, auth_headers, test_wallet):
        """Test wallet verification."""
        response = client.post(
            f"/wallets/{test_wallet.id}/verify",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["verified"] is True
        assert response.json()["provider"] == "wechat"


class TestWalletsSupportedProviders:
    """Test getting supported providers."""

    def test_get_supported_providers(self, client: TestClient):
        """Test getting supported wallet providers."""
        response = client.get("/wallets/providers/supported")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 3
        providers = {p["provider"] for p in data}
        assert providers == {"wechat", "alipay", "unionpay"}
        for p in data:
            assert "name" in p
            assert "verification_method" in p
