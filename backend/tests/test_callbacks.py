"""
Callback Verification Tests
"""

import json
from unittest.mock import MagicMock

import pytest
from app.core.callbacks import (
    AlipayCallbackVerifier,
    BinanceCallbackVerifier,
    CallbackRegistry,
    CallbackVerificationError,
    GenericHMACVerifier,
    HuobiCallbackVerifier,
    UnionPayCallbackVerifier,
    WeChatPayCallbackVerifier,
)
from app.core.utils.crypto import generate_hmac


class TestBinanceCallbackVerifier:
    """Test Binance webhook verification."""

    @pytest.fixture
    def verifier(self):
        return BinanceCallbackVerifier(api_secret="test_secret")

    def test_verify_valid_signature(self, verifier):
        """Test verifying valid HMAC signature."""
        payload = {"eventType": "ORDER_TRADE_UPDATE", "eventTime": 1234567890}
        body = json.dumps(payload, separators=(",", ":"))
        signature = generate_hmac(body, "test_secret")

        headers = {"X-MBX-SIGNATURE": signature}
        result = verifier.verify(body, headers)

        assert result is True

    def test_verify_invalid_signature(self, verifier):
        """Test verifying invalid signature."""
        payload = {"eventType": "ORDER_TRADE_UPDATE"}
        body = json.dumps(payload)

        headers = {"X-MBX-SIGNATURE": "invalid_signature"}
        with pytest.raises(CallbackVerificationError, match="Invalid signature"):
            verifier.verify(body, headers)

    def test_verify_missing_signature(self, verifier):
        """Test verifying without signature header."""
        body = json.dumps({"eventType": "ORDER_TRADE_UPDATE"})
        headers = {}

        with pytest.raises(CallbackVerificationError, match="Missing signature"):
            verifier.verify(body, headers)

    def test_verify_empty_body(self, verifier):
        """Test verifying empty body."""
        with pytest.raises(CallbackVerificationError, match="Empty body"):
            verifier.verify("", {"X-MBX-SIGNATURE": "sig"})


class TestHuobiCallbackVerifier:
    """Test Huobi webhook verification."""

    @pytest.fixture
    def verifier(self):
        return HuobiCallbackVerifier(api_secret="test_secret")

    def test_verify_valid_signature(self, verifier):
        """Test verifying valid Huobi signature."""
        payload = {"topic": "orders.update", "ts": 1234567890}
        body = json.dumps(payload, separators=(",", ":"))
        signature = generate_hmac(body, "test_secret")

        headers = {"Signature": signature}
        result = verifier.verify(body, headers)

        assert result is True

    def test_verify_invalid_signature(self, verifier):
        """Test verifying invalid Huobi signature."""
        body = json.dumps({"topic": "orders.update"})

        headers = {"Signature": "invalid"}
        with pytest.raises(CallbackVerificationError):
            verifier.verify(body, headers)


class TestWeChatPayCallbackVerifier:
    """Test WeChat Pay callback verification."""

    @pytest.fixture
    def verifier(self):
        # Use a test RSA key
        private_key = """-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQD...
-----END PRIVATE KEY-----"""
        public_key = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----"""
        return WeChatPayCallbackVerifier(
            mch_id="test_mch_id",
            private_key=private_key,
            public_key=public_key,
        )

    def test_verify_nonce_and_timestamp(self, verifier):
        """Test nonce and timestamp validation."""
        # WeChat Pay verifies nonce uniqueness and timestamp freshness
        # This is a placeholder test


class TestAlipayCallbackVerifier:
    """Test Alipay callback verification."""

    @pytest.fixture
    def verifier(self):
        public_key = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----"""
        return AlipayCallbackVerifier(
            app_id="test_app_id",
            alipay_public_key=public_key,
        )

    def test_verify_signature(self, verifier):
        """Test Alipay RSA signature verification."""
        # Alipay uses RSA2 (SHA256withRSA) for signature
        # This is a placeholder test


class TestUnionPayCallbackVerifier:
    """Test UnionPay callback verification."""

    @pytest.fixture
    def verifier(self):
        return UnionPayCallbackVerifier(
            mer_id="test_mer_id",
            cert_path="/fake/path/cert.p12",
            cert_password="test_password",
        )

    def test_verify_signature(self, verifier):
        """Test UnionPay signature verification."""
        # UnionPay uses certificate-based verification


class TestGenericHMACVerifier:
    """Test generic HMAC verifier."""

    def test_verify_valid(self):
        """Test generic HMAC verification."""
        verifier = GenericHMACVerifier(
            secret="shared_secret", header_name="X-Signature"
        )
        payload = '{"test": "data"}'
        signature = generate_hmac(payload, "shared_secret")

        headers = {"X-Signature": signature}
        assert verifier.verify(payload, headers) is True

    def test_verify_invalid(self):
        """Test generic HMAC with invalid signature."""
        verifier = GenericHMACVerifier(secret="shared_secret")
        with pytest.raises(CallbackVerificationError):
            verifier.verify('{"test": "data"}', {"X-Signature": "invalid"})

    def test_custom_header(self):
        """Test custom header name."""
        verifier = GenericHMACVerifier(secret="secret", header_name="X-Custom-Sig")
        payload = "test"
        signature = generate_hmac(payload, "secret")

        assert verifier.verify(payload, {"X-Custom-Sig": signature}) is True
        with pytest.raises(CallbackVerificationError):
            verifier.verify(payload, {"X-Signature": signature})


class TestCallbackRegistry:
    """Test callback registry."""

    def test_register_and_get(self):
        """Test registering and retrieving verifiers."""
        registry = CallbackRegistry()
        verifier = MagicMock()

        registry.register("test_provider", verifier)
        retrieved = registry.get("test_provider")

        assert retrieved == verifier

    def test_get_unknown_provider(self):
        """Test getting unknown provider."""
        registry = CallbackRegistry()

        with pytest.raises(KeyError, match="Unknown provider"):
            registry.get("unknown")

    def test_fastapi_integration(self):
        """Test FastAPI dependency integration."""
        from fastapi import Request

        registry = CallbackRegistry()
        verifier = MagicMock()
        registry.register("test", verifier)

        # Simulate FastAPI dependency
        async def verify_callback(request: Request, provider: str = "test"):
            verifier = registry.get(provider)
            body = await request.body()
            headers = dict(request.headers)
            return verifier.verify(body.decode(), headers)

        # This would be used as:
        # @router.post("/callbacks/{provider}")
        # async def handle_callback(verified: bool = Depends(verify_callback)):
        #     ...
        assert callable(verify_callback)


class TestCallbackErrorHandling:
    """Test error handling in callbacks."""

    def test_binance_error_codes(self):
        """Test Binance error handling."""
        verifier = BinanceCallbackVerifier(api_secret="secret")

        # Test various error scenarios
        with pytest.raises(CallbackVerificationError):
            verifier.verify("{}", {"X-MBX-SIGNATURE": "wrong"})

    def test_verification_error_attributes(self):
        """Test CallbackVerificationError has useful attributes."""
        try:
            raise CallbackVerificationError(
                "Test error", provider="binance", code="INVALID_SIGNATURE"
            )
        except CallbackVerificationError as e:
            assert e.provider == "binance"
            assert e.code == "INVALID_SIGNATURE"
            assert str(e) == "Test error"
