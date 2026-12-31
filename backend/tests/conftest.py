"""
Pytest configuration and fixtures
"""

import os
import sys
import tempfile
from datetime import datetime
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ===================== Test Database =====================

# Create a single test database file for the entire session
TEST_DB_FILE = tempfile.NamedTemporaryFile(suffix='.db', delete=False).name
os.environ['DATABASE_URL'] = f"sqlite:///{TEST_DB_FILE}"

# Now import after setting DATABASE_URL
from app.core.db import Base, engine, SessionLocal
from app.core.models import User, Card, Wallet, Transaction, CryptoOrder, Config
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    """Create all tables before tests."""
    print(f"Creating tables on engine: {engine.url}")
    print(f"Tables before create_all: {list(Base.metadata.tables.keys())}")
    Base.metadata.create_all(bind=engine)
    print(f"Tables after create_all: {list(Base.metadata.tables.keys())}")
    from sqlalchemy import inspect
    inspector = inspect(engine)
    print(f"Tables in DB: {inspector.get_table_names()}")
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    """Create a fresh database session for each test."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function", autouse=True)
def clean_db_after_test():
    """Clean all tables after each test."""
    yield
    # Cleanup after test completes
    session = SessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
    finally:
        session.close()


@pytest.fixture(scope="function")
def client() -> Generator[TestClient, None, None]:
    """Create a test client."""
    with TestClient(app) as c:
        yield c


# ===================== Test Data Fixtures =====================

@pytest.fixture
def test_user(db_session: Session) -> User:
    """Create a test user."""
    from app.core.security import get_password_hash

    user = User(
        username="testuser",
        email="test@example.com",
        password_hash=get_password_hash("testpassword123"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_user_inactive(db_session: Session) -> User:
    """Create an inactive test user."""
    from app.core.security import get_password_hash

    user = User(
        username="inactiveuser",
        email="inactive@example.com",
        password_hash=get_password_hash("testpassword123"),
        is_active=False,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(test_user: User, client: TestClient) -> dict:
    """Get authentication headers for test user."""
    response = client.post(
        "/auth/login",
        data={"username": test_user.username, "password": "testpassword123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_card(db_session: Session, test_user: User) -> Card:
    """Create a test card."""
    from app.core.utils.crypto import encrypt_sensitive, hash_card_number

    card = Card(
        user_id=test_user.id,
        card_number_encrypted=encrypt_sensitive("4111111111111111"),
        card_number_hash=hash_card_number("4111111111111111"),
        card_type="debit",
        last4="1111",
        expiry_month=12,
        expiry_year=2028,
        cardholder_name_encrypted=encrypt_sensitive("Test User"),
        issuing_bank="Test Bank",
        status=True,
        is_default=True,
    )
    db_session.add(card)
    db_session.commit()
    db_session.refresh(card)
    return card


@pytest.fixture
def test_wallet(db_session: Session, test_user: User) -> Wallet:
    """Create a test wallet."""
    from app.core.utils.crypto import encrypt_sensitive, hash_provider_user_id

    wallet = Wallet(
        user_id=test_user.id,
        provider="wechat",
        provider_user_id_hash=hash_provider_user_id("wechat", "oTestOpenId123"),
        provider_user_id_encrypted=encrypt_sensitive("oTestOpenId123"),
        alias="My WeChat",
        status=True,
        is_default=True,
    )
    db_session.add(wallet)
    db_session.commit()
    db_session.refresh(wallet)
    return wallet


@pytest.fixture
def test_crypto_order(db_session: Session, test_user: User) -> CryptoOrder:
    """Create a test crypto order using OrderService."""
    from app.core.order_state import get_order_service
    from decimal import Decimal

    order_service = get_order_service(db_session)
    order = order_service.create_order(
        user_id=test_user.id,
        usdc_amount=Decimal("0"),
        usdt_amount=Decimal("100.0"),
        idempotency_key="test_idem_123"
    )
    # Set additional fields
    order.exchange = "binance"
    order.symbol = "USDT/USDT"
    order.side = "BUY"
    order.order_type = "MARKET"
    db_session.commit()
    db_session.refresh(order)
    return order


# ===================== Utility Fixtures =====================

@pytest.fixture
def sample_idempotency_key() -> str:
    """Generate a sample idempotency key."""
    import uuid
    return f"test_{uuid.uuid4().hex[:32]}"


@pytest.fixture
def mock_exchange_response():
    """Mock exchange API response."""
    return {
        "orderId": 123456789,
        "clientOrderId": "test_client_123",
        "symbol": "USDTUSDT",
        "status": "FILLED",
        "side": "BUY",
        "type": "MARKET",
        "price": "1.0000",
        "origQty": "100.0000",
        "executedQty": "100.0000",
        "cummulativeQuoteQty": "100.0000",
        "avgPrice": "1.0000",
        "time": 1234567890000,
        "updateTime": 1234567890000,
    }