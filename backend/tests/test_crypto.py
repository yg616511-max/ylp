"""
Encryption Utilities Tests
"""

import pytest
from app.core.utils.crypto import (
    decrypt,
    decrypt_sensitive,
    encrypt,
    encrypt_sensitive,
    generate_hmac,
    generate_idempotency_key,
    hash_card_number,
    hash_provider_user_id,
    verify_hmac,
)


class TestAESGCMEncryption:
    """Test AES-256-GCM encryption."""

    def test_encrypt_decrypt_roundtrip(self):
        """Test encrypt/decrypt roundtrip."""
        plaintext = "sensitive data: 4111-1111-1111-1111"
        ciphertext = encrypt_sensitive(plaintext)
        decrypted = decrypt_sensitive(ciphertext)
        assert decrypted == plaintext

    def test_encrypt_decrypt_with_associated_data(self):
        """Test encrypt/decrypt with associated data (AAD)."""
        plaintext = "user secret data"
        aad = "user_id:12345"
        ciphertext = encrypt_sensitive(plaintext, associated_data=aad)
        decrypted = decrypt_sensitive(ciphertext, associated_data=aad)
        assert decrypted == plaintext

    def test_decrypt_wrong_aad_fails(self):
        """Test decryption fails with wrong associated data."""
        plaintext = "user secret data"
        ciphertext = encrypt_sensitive(plaintext, associated_data="user_id:12345")

        with pytest.raises(ValueError, match="decrypt"):
            decrypt_sensitive(ciphertext, associated_data="user_id:99999")

    def test_decrypt_tampered_ciphertext_fails(self):
        """Test decryption fails with tampered ciphertext."""
        plaintext = "sensitive data"
        ciphertext = encrypt_sensitive(plaintext)

        # Tamper with the ciphertext (modify a byte)
        import base64

        data = base64.b64decode(ciphertext)
        tampered = bytearray(data)
        tampered[10] ^= 0xFF  # Flip a bit in the ciphertext
        tampered_b64 = base64.b64encode(tampered).decode("utf-8")

        with pytest.raises(ValueError, match="decrypt"):
            decrypt_sensitive(tampered_b64)

    def test_encrypt_different_outputs(self):
        """Test encryption produces different output each time (nonce)."""
        plaintext = "same data"
        ciphertexts = [encrypt_sensitive(plaintext) for _ in range(10)]
        # All should be different due to random nonce
        assert len(set(ciphertexts)) == 10

    def test_empty_string(self):
        """Test encrypting empty string."""
        ciphertext = encrypt_sensitive("")
        decrypted = decrypt_sensitive(ciphertext)
        assert decrypted == ""

    def test_unicode_string(self):
        """Test encrypting unicode string."""
        plaintext = "敏感数据: 中文测试 🔐"
        ciphertext = encrypt_sensitive(plaintext)
        decrypted = decrypt_sensitive(ciphertext)
        assert decrypted == plaintext

    def test_long_string(self):
        """Test encrypting long string."""
        plaintext = "x" * 10000
        ciphertext = encrypt_sensitive(plaintext)
        decrypted = decrypt_sensitive(ciphertext)
        assert decrypted == plaintext


class TestLegacyAESCBC:
    """Test legacy AES-CBC encryption (deprecated)."""

    def test_encrypt_decrypt_roundtrip(self):
        """Test legacy encrypt/decrypt."""
        plaintext = "legacy data"
        ciphertext = encrypt(plaintext)
        decrypted = decrypt(ciphertext)
        assert decrypted == plaintext

    def test_deprecation_warning(self):
        """Test deprecation warning is raised."""
        import warnings

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            encrypt("test")
            assert len(w) == 1
            assert issubclass(w[0].category, DeprecationWarning)
            assert "AES-CBC" in str(w[0].message)


class TestCardHashing:
    """Test card number hashing."""

    def test_hash_deterministic(self):
        """Test hash is deterministic."""
        card = "4111111111111111"
        hash1 = hash_card_number(card)
        hash2 = hash_card_number(card)
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 hex

    def test_hash_different_cards(self):
        """Test different cards have different hashes."""
        hash1 = hash_card_number("4111111111111111")
        hash2 = hash_card_number("5555555555554444")
        assert hash1 != hash2

    def test_hash_same_last4_different_hash(self):
        """Test same last4 but different cards have different hashes."""
        hash1 = hash_card_number("4111111111111111")
        hash2 = hash_card_number("4222222222221111")
        assert hash1 != hash2

    def test_hash_format(self):
        """Test hash format (hex)."""
        hash_val = hash_card_number("4111111111111111")
        assert all(c in "0123456789abcdef" for c in hash_val)


class TestProviderHashing:
    """Test provider user ID hashing."""

    def test_hash_deterministic(self):
        """Test hash is deterministic."""
        hash1 = hash_provider_user_id("wechat", "oTest123")
        hash2 = hash_provider_user_id("wechat", "oTest123")
        assert hash1 == hash2

    def test_different_providers_different_hash(self):
        """Test different providers with same ID have different hashes."""
        hash1 = hash_provider_user_id("wechat", "123456")
        hash2 = hash_provider_user_id("alipay", "123456")
        assert hash1 != hash2

    def test_same_provider_different_id_different_hash(self):
        """Test same provider different IDs have different hashes."""
        hash1 = hash_provider_user_id("wechat", "id1")
        hash2 = hash_provider_user_id("wechat", "id2")
        assert hash1 != hash2


class TestIdempotencyKey:
    """Test idempotency key generation."""

    def test_format(self):
        """Test key format."""
        key = generate_idempotency_key()
        assert key.startswith("idem_")
        parts = key.split("_")
        assert len(parts) == 2
        assert len(parts[1]) == 32

    def test_unique(self):
        """Test keys are unique."""
        keys = {generate_idempotency_key() for _ in range(1000)}
        assert len(keys) == 1000

    def test_custom_prefix(self):
        """Test custom prefix."""
        key = generate_idempotency_key("custom")
        assert key.startswith("custom_")


class TestHMAC:
    """Test HMAC functions."""

    def test_generate_verify(self):
        """Test generate and verify HMAC."""
        payload = "test payload data"
        secret = "shared_secret"
        signature = generate_hmac(payload, secret)
        assert verify_hmac(payload, signature, secret) is True

    def test_verify_wrong_signature(self):
        """Test verify fails with wrong signature."""
        assert verify_hmac("payload", "wrong_sig", "secret") is False

    def test_verify_wrong_secret(self):
        """Test verify fails with wrong secret."""
        payload = "payload"
        secret1 = "secret1"
        secret2 = "secret2"
        signature = generate_hmac(payload, secret1)
        assert verify_hmac(payload, signature, secret2) is False

    def test_verify_wrong_payload(self):
        """Test verify fails with wrong payload."""
        secret = "secret"
        signature = generate_hmac("payload1", secret)
        assert verify_hmac("payload2", signature, secret) is False

    def test_timing_safe(self):
        """Test verification is timing-safe (uses hmac.compare_digest)."""
        # This tests that we use compare_digest internally
        payload = "x" * 1000
        secret = "secret"
        signature = generate_hmac(payload, secret)

        # Should not raise
        assert verify_hmac(payload, signature, secret) is True

        # Even with very different signatures, should not leak timing info
        # (can't easily test timing in unit test, but we verify implementation uses compare_digest)
        import inspect

        source = inspect.getsource(verify_hmac)
        assert "compare_digest" in source


class TestEncryptionIntegration:
    """Integration tests for encryption in models."""

    def test_card_encryption_workflow(self):
        """Test full card encryption workflow."""
        from app.core.models import Card
        from app.core.utils.crypto import (
            decrypt_sensitive,
            encrypt_sensitive,
            hash_card_number,
        )

        card_number = "4111111111111111"
        cardholder = "John Doe"

        # Encrypt
        encrypted_number = encrypt_sensitive(card_number)
        encrypted_name = encrypt_sensitive(cardholder)
        card_hash = hash_card_number(card_number)
        last4 = card_number[-4:]

        # Simulate model creation
        card = Card(
            user_id=1,
            card_number_encrypted=encrypted_number,
            card_number_hash=card_hash,
            card_type="debit",
            last4=last4,
            expiry_month=12,
            expiry_year=2028,
            cardholder_name=encrypted_name,
        )

        # Decrypt for use
        decrypted_number = decrypt_sensitive(card.card_number_encrypted)
        decrypted_name = decrypt_sensitive(card.cardholder_name)

        assert decrypted_number == card_number
        assert decrypted_name == cardholder
        assert card.last4 == "1111"
        assert card.card_number_hash == hash_card_number(card_number)

    def test_wallet_encryption_workflow(self):
        """Test full wallet encryption workflow."""
        from app.core.models import Wallet
        from app.core.utils.crypto import (
            decrypt_sensitive,
            encrypt_sensitive,
            hash_provider_user_id,
        )

        provider = "wechat"
        provider_user_id = "oTestOpenId123456789"

        encrypted_id = encrypt_sensitive(provider_user_id)
        provider_hash = hash_provider_user_id(provider, provider_user_id)

        wallet = Wallet(
            user_id=1,
            provider=provider,
            provider_user_id_hash=provider_hash,
            provider_user_id_encrypted=encrypted_id,
            alias="My WeChat",
        )

        decrypted_id = decrypt_sensitive(wallet.provider_user_id_encrypted)
        assert decrypted_id == provider_user_id
        assert wallet.provider_user_id_hash == hash_provider_user_id(
            provider, provider_user_id
        )
