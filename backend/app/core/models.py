"""
Database Models for YLPay
Extended with fields for exchange integration, state machine, and audit trail.
"""

from datetime import datetime

from app.core.utils.crypto import hash_card_number, hash_provider_user_id
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .db import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    is_superuser = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    cards = relationship("Card", back_populates="user", cascade="all, delete-orphan")
    wallets = relationship(
        "Wallet", back_populates="user", cascade="all, delete-orphan"
    )
    transactions = relationship(
        "Transaction", back_populates="user", cascade="all, delete-orphan"
    )
    crypto_orders = relationship(
        "CryptoOrder", back_populates="user", cascade="all, delete-orphan"
    )


class Card(Base):
    __tablename__ = "cards"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # Encrypted card number (AES-256-GCM)
    card_number_encrypted = Column(Text, nullable=False)
    # Hash for duplicate detection (HMAC-SHA256)
    card_number_hash = Column(String(64), nullable=False, index=True)

    # Plain text fields (safe to display)
    card_type = Column(String(10), nullable=False)  # "debit", "credit", "prepaid"
    last4 = Column(String(4), nullable=False)
    expiry_month = Column(Integer, nullable=False)
    expiry_year = Column(Integer, nullable=False)

    # Optional encrypted metadata
    cardholder_name_encrypted = Column(Text, nullable=True)
    issuing_bank = Column(String(50), nullable=True)

    status = Column(Boolean, default=True, nullable=False)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    user = relationship("User", back_populates="cards")
    transactions = relationship("Transaction", back_populates="card")

    # ===================== Class Methods =====================

    @classmethod
    def hash_card_number(cls, card_number: str) -> str:
        """Create deterministic hash for duplicate detection."""
        return hash_card_number(card_number)

    @classmethod
    def get_last4(cls, card_number: str) -> str:
        """Extract last 4 digits."""
        digits = "".join(filter(str.isdigit, card_number))
        return digits[-4:] if len(digits) >= 4 else "****"

    @property
    def cardholder_name(self) -> str | None:
        """Decrypt and return cardholder name."""
        from app.core.utils.crypto import decrypt_sensitive

        if self.cardholder_name_encrypted:
            return decrypt_sensitive(self.cardholder_name_encrypted)
        return None

    @cardholder_name.setter
    def cardholder_name(self, value: str | None) -> None:
        """Encrypt and set cardholder name."""
        from app.core.utils.crypto import encrypt_sensitive

        if value:
            self.cardholder_name_encrypted = encrypt_sensitive(value)
        else:
            self.cardholder_name_encrypted = None


class Wallet(Base):
    __tablename__ = "wallets"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    provider = Column(
        String(20), nullable=False, index=True
    )  # "wechat", "alipay", "unionpay"

    # Hash for duplicate detection (HMAC-SHA256)
    provider_user_id_hash = Column(String(64), nullable=False, index=True)
    # Encrypted provider user ID (AES-256-GCM)
    provider_user_id_encrypted = Column(Text, nullable=False)

    alias = Column(String(50), nullable=True)
    status = Column(Boolean, default=False, nullable=False)  # bound
    is_default = Column(Boolean, default=False, nullable=False)
    wallet_metadata = Column(Text, nullable=True)  # JSON for provider-specific data
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    user = relationship("User", back_populates="wallets")
    transactions = relationship("Transaction", back_populates="wallet")

    # Unique constraint: one wallet per provider per user
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "provider_user_id_hash",
            name="uq_user_provider_wallet",
        ),
    )

    # ===================== Class Methods =====================

    @classmethod
    def hash_provider_user_id(cls, provider: str, provider_user_id: str) -> str:
        """Create deterministic hash for duplicate detection."""
        return hash_provider_user_id(provider, provider_user_id)


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    card_id = Column(Integer, ForeignKey("cards.id"), nullable=True, index=True)
    wallet_id = Column(Integer, ForeignKey("wallets.id"), nullable=True, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="CNY", nullable=False)
    status = Column(
        String(20), default="pending", index=True, nullable=False
    )  # pending, processing, completed, failed, cancelled, refunded
    transaction_type = Column(
        String(20), default="payment", nullable=False
    )  # deposit, withdrawal, transfer, payment, refund, fee
    reference_id = Column(String(100), nullable=True, index=True)
    description = Column(Text, nullable=True)
    fee = Column(Float, default=0.0, nullable=False)
    tx_metadata = Column(Text, nullable=True)  # JSON
    created_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    settled_at = Column(DateTime, nullable=True, index=True)

    # Relationships
    user = relationship("User", back_populates="transactions")
    card = relationship("Card", back_populates="transactions")
    wallet = relationship("Wallet", back_populates="transactions")


class CryptoOrder(Base):
    __tablename__ = "crypto_orders"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # Order amounts (USDC + USDT purchase)
    usdc_amount = Column(Float, default=0.0, nullable=False)
    usdt_amount = Column(Float, default=0.0, nullable=False)
    total_usdt = Column(Float, nullable=False)  # Total in USDT equivalent

    # State machine status
    status = Column(String(30), default="CREATED", index=True, nullable=False)

    # Idempotency key for exactly-once semantics
    idempotency_key = Column(String(100), unique=True, nullable=False, index=True)

    # Exchange integration
    exchange = Column(String(20), default="binance", nullable=False)
    symbol = Column(String(20), default="USDT/USDT", nullable=False)
    exchange_order_id = Column(String(100), nullable=True, index=True)
    client_order_id = Column(String(100), nullable=True, index=True)

    # Order execution details
    side = Column(String(10), default="BUY", nullable=False)
    order_type = Column(String(10), default="MARKET", nullable=False)
    price = Column(Float, nullable=True)
    orig_qty = Column(Float, nullable=True)
    executed_qty = Column(Float, default=0.0, nullable=False)
    cummulative_quote_qty = Column(Float, default=0.0, nullable=False)
    avg_price = Column(Float, nullable=True)

    # Withdrawal info
    withdrawal_id = Column(String(100), nullable=True, index=True)
    withdrawal_address = Column(String(200), nullable=True)
    withdrawal_network = Column(String(20), nullable=True)
    withdrawal_tx_hash = Column(String(100), nullable=True)
    withdrawal_status = Column(String(30), nullable=True)

    # Blockchain
    tx_hash = Column(String(100), nullable=True, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True
    )
    submitted_at = Column(DateTime, nullable=True)
    filled_at = Column(DateTime, nullable=True)
    withdrawal_initiated_at = Column(DateTime, nullable=True)
    withdrawal_confirmed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True, index=True)

    # Error tracking
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    # Relationship
    user = relationship("User", back_populates="crypto_orders")
    audit_logs = relationship(
        "CryptoOrderAuditLog",
        back_populates="order",
        order_by="CryptoOrderAuditLog.created_at",
    )

    # Indexes
    __table_args__ = (
        Index("ix_crypto_order_user_status", "user_id", "status"),
        Index("ix_crypto_order_exchange_order", "exchange_order_id"),
        Index("ix_crypto_order_withdrawal", "withdrawal_id"),
    )


class CryptoOrderAuditLog(Base):
    """Audit log for crypto order state transitions."""

    __tablename__ = "crypto_order_audit_log"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer, ForeignKey("crypto_orders.id"), nullable=False, index=True
    )
    from_state = Column(String(30), nullable=False)
    to_state = Column(String(30), nullable=False)
    trigger = Column(String(30), nullable=False)
    audit_metadata = Column(Text, nullable=True)  # JSON
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationship
    order = relationship("CryptoOrder", back_populates="audit_logs")


class Config(Base):
    """Global configuration key-value store."""

    __tablename__ = "config"
    key = Column(String(100), primary_key=True)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    is_sensitive = Column(Boolean, default=False)
    category = Column(String(50), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ===================== Helper Functions =====================


def get_crypto_order_status_enum():
    """Return valid status values for CryptoOrder."""
    return [
        "CREATED",
        "SUBMITTING",
        "SUBMITTED",
        "PENDING",
        "PARTIALLY_FILLED",
        "FILLED",
        "WITHDRAWING",
        "WITHDRAWAL_PENDING",
        "WITHDRAWAL_COMPLETED",
        "COMPLETED",
        "CANCELLED",
        "FAILED",
        "EXPIRED",
    ]


def get_transaction_status_enum():
    """Return valid status values for Transaction."""
    return [
        "pending",
        "processing",
        "completed",
        "failed",
        "cancelled",
        "refunded",
    ]
