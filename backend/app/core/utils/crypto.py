"""
Encryption Utilities - AES-256-GCM for sensitive data encryption
"""

import base64
import os

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# Load key from environment (32 bytes for AES-256)
AES_KEY = os.getenv("AES_KEY", "default_aes_key_1234567890123456")[:32].encode("utf-8")

# For key derivation from password if needed
SALT = os.getenv("AES_SALT", "default_salt_123456").encode("utf-8")


def _derive_key(password: bytes | None = None, salt: bytes | None = None) -> bytes:
    """Derive AES-256 key from password using PBKDF2."""
    if password is None:
        return AES_KEY
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt or SALT,
        iterations=100000,
        backend=default_backend(),
    )
    return kdf.derive(password)


def encrypt_sensitive(plaintext: str, associated_data: str | None = None) -> str:
    """
    Encrypt sensitive data using AES-256-GCM.

    Args:
        plaintext: The data to encrypt
        associated_data: Optional associated data for authentication (e.g., user_id, record_id)

    Returns:
        Base64 encoded string: nonce + ciphertext + tag
    """
    # Generate random nonce (12 bytes for GCM)
    nonce = os.urandom(12)

    # Prepare associated data
    aad = associated_data.encode("utf-8") if associated_data else None

    # Encrypt
    cipher = Cipher(
        algorithms.AES(AES_KEY), modes.GCM(nonce), backend=default_backend()
    )
    encryptor = cipher.encryptor()

    if aad:
        encryptor.authenticate_additional_data(aad)

    ciphertext = encryptor.update(plaintext.encode("utf-8")) + encryptor.finalize()
    tag = encryptor.tag

    # Combine: nonce + ciphertext + tag
    return base64.b64encode(nonce + ciphertext + tag).decode("utf-8")


def decrypt_sensitive(ciphertext_b64: str, associated_data: str | None = None) -> str:
    """
    Decrypt sensitive data using AES-256-GCM.

    Args:
        ciphertext_b64: Base64 encoded ciphertext (nonce + ciphertext + tag)
        associated_data: Optional associated data for authentication

    Returns:
        Decrypted plaintext string

    Raises:
        ValueError: If decryption fails (tampered data, wrong key, etc.)
    """
    data = base64.b64decode(ciphertext_b64)

    # Extract components
    nonce = data[:12]
    tag = data[-16:]
    ciphertext = data[12:-16]

    # Prepare associated data
    aad = associated_data.encode("utf-8") if associated_data else None

    # Decrypt
    cipher = Cipher(
        algorithms.AES(AES_KEY), modes.GCM(nonce, tag), backend=default_backend()
    )
    decryptor = cipher.decryptor()

    if aad:
        decryptor.authenticate_additional_data(aad)

    plaintext = decryptor.update(ciphertext) + decryptor.finalize()
    return plaintext.decode("utf-8")


# ===================== Legacy Compatibility =====================


def encrypt(plaintext: str) -> str:
    """Legacy AES-CBC encryption (deprecated, use encrypt_sensitive)."""
    import warnings

    warnings.warn(
        "encrypt() uses deprecated AES-CBC. Use encrypt_sensitive() instead.",
        DeprecationWarning,
    )

    key = AES_KEY
    iv = os.urandom(16)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()

    # PKCS7 padding
    pad_len = 16 - (len(plaintext.encode("utf-8")) % 16)
    padded = plaintext.encode("utf-8") + bytes([pad_len] * pad_len)

    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(iv + ciphertext).decode("utf-8")


def decrypt(ciphertext_b64: str) -> str:
    """Legacy AES-CBC decryption (deprecated, use decrypt_sensitive)."""
    import warnings

    warnings.warn(
        "decrypt() uses deprecated AES-CBC. Use decrypt_sensitive() instead.",
        DeprecationWarning,
    )

    key = AES_KEY
    data = base64.b64decode(ciphertext_b64)
    iv = data[:16]
    ciphertext = data[16:]

    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    plaintext = decryptor.update(ciphertext) + decryptor.finalize()

    # Remove PKCS7 padding
    pad_len = plaintext[-1]
    return plaintext[:-pad_len].decode("utf-8")


# ===================== Hashing Helpers =====================

import hashlib
import hmac


def hash_card_number(card_number: str) -> str:
    """Create a deterministic hash of card number for duplicate detection."""
    # Use HMAC-SHA256 with a fixed secret
    secret = os.getenv("CARD_HASH_SECRET", "card_hash_secret_123456789012").encode(
        "utf-8"
    )
    return hmac.new(secret, card_number.encode("utf-8"), hashlib.sha256).hexdigest()


def hash_provider_user_id(provider: str, provider_user_id: str) -> str:
    """Create a deterministic hash of provider user ID for duplicate detection."""
    secret = os.getenv(
        "PROVIDER_HASH_SECRET", "provider_hash_secret_123456789012"
    ).encode("utf-8")
    data = f"{provider}:{provider_user_id}".encode()
    return hmac.new(secret, data, hashlib.sha256).hexdigest()


def generate_idempotency_key(prefix: str = "idem") -> str:
    """Generate a unique idempotency key."""
    import uuid

    return f"{prefix}_{uuid.uuid4().hex[:32]}"


def verify_hmac(payload: str, signature: str, secret: str) -> bool:
    """Verify HMAC-SHA256 signature."""
    expected = hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def generate_hmac(payload: str, secret: str) -> str:
    """Generate HMAC-SHA256 signature."""
    return hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
