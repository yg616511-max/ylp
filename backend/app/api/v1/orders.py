"""
Transaction & Order API Routes - Fiat transactions and Crypto orders
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field, validator
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_
from typing import List, Optional
from decimal import Decimal
from datetime import datetime

from app.core.security import get_current_user, get_current_active_user
from app.core.db import SessionLocal
from app.core.models import Transaction, CryptoOrder, Card, Wallet, User

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ===================== Request/Response Models =====================

class TransactionCreate(BaseModel):
    amount: Decimal = Field(..., gt=0, max_digits=18, decimal_places=8)
    currency: str = Field("CNY", pattern=r"^(CNY|USD|USDT|USDC)$")
    transaction_type: str = Field(..., pattern=r"^(deposit|withdrawal|transfer|payment|refund|fee)$")
    card_id: Optional[int] = None
    wallet_id: Optional[int] = None
    description: Optional[str] = Field(None, max_length=500)
    reference_id: Optional[str] = Field(None, max_length=100)
    metadata: Optional[dict] = Field(default_factory=dict)


class TransactionResponse(BaseModel):
    id: int
    transaction_type: str
    amount: Decimal
    currency: str
    status: str
    card_id: Optional[int]
    wallet_id: Optional[int]
    reference_id: Optional[str]
    description: Optional[str]
    fee: Optional[Decimal]
    settled_at: Optional[str]
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class TransactionListQuery(BaseModel):
    transaction_type: Optional[str] = None
    status: Optional[str] = None
    currency: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    min_amount: Optional[Decimal] = None
    max_amount: Optional[Decimal] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class CryptoOrderCreate(BaseModel):
    total_usdt: Decimal = Field(..., gt=0, max_digits=18, decimal_places=8, description="Total USDT amount to purchase")
    payment_method: str = Field(..., pattern=r"^(card|wallet)$", description="Payment method: card or wallet")
    payment_method_id: int = Field(..., description="Card ID or Wallet ID")
    exchange: str = Field("binance", pattern=r"^(binance|huobi)$")
    symbol: str = Field("USDT/USDT", description="Trading symbol (USDT/USDT for spot buy)")
    idempotency_key: Optional[str] = Field(None, max_length=64, description="Client-generated idempotency key")


class CryptoOrderResponse(BaseModel):
    id: int
    total_usdt: Decimal
    status: str
    exchange: str
    symbol: str
    side: str
    order_type: str
    price: Optional[Decimal]
    orig_qty: Optional[Decimal]
    executed_qty: Decimal
    cummulative_quote_qty: Decimal
    avg_price: Optional[Decimal]
    exchange_order_id: Optional[str]
    client_order_id: Optional[str]
    withdrawal_status: Optional[str]
    withdrawal_address: Optional[str]
    tx_hash: Optional[str]
    error_message: Optional[str]
    retry_count: int
    created_at: str
    updated_at: str
    submitted_at: Optional[str]
    filled_at: Optional[str]
    completed_at: Optional[str]

    class Config:
        from_attributes = True


class CryptoOrderListQuery(BaseModel):
    status: Optional[str] = None
    exchange: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class CryptoOrderRetry(BaseModel):
    force: bool = Field(False, description="Force retry even if not in retryable state")


# ===================== Helper Functions =====================

def validate_payment_method(db: Session, user_id: int, method: str, method_id: int) -> tuple:
    """Validate payment method belongs to user and is active."""
    if method == "card":
        obj = db.query(Card).filter(Card.id == method_id, Card.user_id == user_id, Card.status == True).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Card not found or inactive")
        return obj, None
    elif method == "wallet":
        obj = db.query(Wallet).filter(Wallet.id == method_id, Wallet.user_id == user_id, Wallet.status == True).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Wallet not found or inactive")
        return None, obj
    else:
        raise HTTPException(status_code=400, detail="Invalid payment method")


# ===================== Fiat Transaction Routes =====================

@router.post("/transactions", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    tx_data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new fiat transaction."""
    # Validate payment method if provided
    if tx_data.card_id:
        card = db.query(Card).filter(Card.id == tx_data.card_id, Card.user_id == current_user.id, Card.status == True).first()
        if not card:
            raise HTTPException(status_code=404, detail="Card not found or inactive")
    if tx_data.wallet_id:
        wallet = db.query(Wallet).filter(Wallet.id == tx_data.wallet_id, Wallet.user_id == current_user.id, Wallet.status == True).first()
        if not wallet:
            raise HTTPException(status_code=404, detail="Wallet not found or inactive")

    transaction = Transaction(
        user_id=current_user.id,
        amount=tx_data.amount,
        currency=tx_data.currency,
        transaction_type=tx_data.transaction_type,
        card_id=tx_data.card_id,
        wallet_id=tx_data.wallet_id,
        description=tx_data.description,
        reference_id=tx_data.reference_id,
        status="pending",
        tx_metadata=tx_data.metadata
    )

    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    return TransactionResponse(
        id=transaction.id,
        transaction_type=transaction.transaction_type,
        amount=transaction.amount,
        currency=transaction.currency,
        status=transaction.status,
        card_id=transaction.card_id,
        wallet_id=transaction.wallet_id,
        reference_id=transaction.reference_id,
        description=transaction.description,
        fee=transaction.fee,
        settled_at=transaction.settled_at.isoformat() if transaction.settled_at else None,
        created_at=transaction.created_at.isoformat() if transaction.created_at else None,
        updated_at=transaction.updated_at.isoformat() if transaction.updated_at else None
    )


@router.get("/transactions", response_model=List[TransactionResponse])
async def list_transactions(
    transaction_type: Optional[str] = Query(None, pattern=r"^(deposit|withdrawal|transfer|payment|refund|fee)$"),
    tx_status: Optional[str] = Query(None, alias="status", pattern=r"^(pending|processing|completed|failed|cancelled|refunded)$"),
    currency: Optional[str] = Query(None, pattern=r"^(CNY|USD|USDT|USDC)$"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    min_amount: Optional[Decimal] = None,
    max_amount: Optional[Decimal] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List user's fiat transactions with filters and pagination."""
    query = db.query(Transaction).filter(Transaction.user_id == current_user.id)

    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)
    if tx_status:
        query = query.filter(Transaction.status == tx_status)
    if currency:
        query = query.filter(Transaction.currency == currency)
    if start_date:
        query = query.filter(Transaction.created_at >= start_date)
    if end_date:
        query = query.filter(Transaction.created_at <= end_date)
    if min_amount is not None:
        query = query.filter(Transaction.amount >= min_amount)
    if max_amount is not None:
        query = query.filter(Transaction.amount <= max_amount)

    total = query.count()
    transactions = query.order_by(desc(Transaction.created_at)).offset((page - 1) * page_size).limit(page_size).all()

    return [
        TransactionResponse(
            id=t.id,
            transaction_type=t.transaction_type,
            amount=t.amount,
            currency=t.currency,
            status=t.status,
            card_id=t.card_id,
            wallet_id=t.wallet_id,
            reference_id=t.reference_id,
            description=t.description,
            fee=t.fee,
            settled_at=t.settled_at.isoformat() if t.settled_at else None,
            created_at=t.created_at.isoformat() if t.created_at else None,
            updated_at=t.updated_at.isoformat() if t.updated_at else None
        )
        for t in transactions
    ]


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get single transaction details."""
    transaction = db.query(Transaction).filter(Transaction.id == transaction_id, Transaction.user_id == current_user.id).first()
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    return TransactionResponse(
        id=transaction.id,
        transaction_type=transaction.transaction_type,
        amount=transaction.amount,
        currency=transaction.currency,
        status=transaction.status,
        card_id=transaction.card_id,
        wallet_id=transaction.wallet_id,
        reference_id=transaction.reference_id,
        description=transaction.description,
        fee=transaction.fee,
        settled_at=transaction.settled_at.isoformat() if transaction.settled_at else None,
        created_at=transaction.created_at.isoformat() if transaction.created_at else None,
        updated_at=transaction.updated_at.isoformat() if transaction.updated_at else None
    )


@router.post("/transactions/{transaction_id}/cancel", response_model=TransactionResponse)
async def cancel_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Cancel a pending transaction."""
    transaction = db.query(Transaction).filter(Transaction.id == transaction_id, Transaction.user_id == current_user.id).first()
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    if transaction.status not in ["pending", "processing"]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel transaction in {transaction.status} status")

    transaction.status = "cancelled"
    db.commit()
    db.refresh(transaction)

    return TransactionResponse(
        id=transaction.id,
        transaction_type=transaction.transaction_type,
        amount=transaction.amount,
        currency=transaction.currency,
        status=transaction.status,
        card_id=transaction.card_id,
        wallet_id=transaction.wallet_id,
        reference_id=transaction.reference_id,
        description=transaction.description,
        fee=transaction.fee,
        settled_at=transaction.settled_at.isoformat() if transaction.settled_at else None,
        created_at=transaction.created_at.isoformat() if transaction.created_at else None,
        updated_at=transaction.updated_at.isoformat() if transaction.updated_at else None
    )


# ===================== Crypto Order Routes =====================

@router.post("/crypto/orders", response_model=CryptoOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_crypto_order(
    order_data: CryptoOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new crypto purchase order (USDC/USDT)."""
    # Validate payment method
    if order_data.payment_method == "card":
        card, _ = validate_payment_method(db, current_user.id, "card", order_data.payment_method_id)
    else:
        _, wallet = validate_payment_method(db, current_user.id, "wallet", order_data.payment_method_id)

    # Check for existing order with same idempotency key
    if order_data.idempotency_key:
        existing = db.query(CryptoOrder).filter(
            CryptoOrder.user_id == current_user.id,
            CryptoOrder.idempotency_key == order_data.idempotency_key
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Order with this idempotency key already exists (ID: {existing.id})"
            )

    # Create crypto order record (initial state: CREATED)
    order = CryptoOrder(
        user_id=current_user.id,
        total_usdt=order_data.total_usdt,
        status="CREATED",
        exchange=order_data.exchange,
        symbol=order_data.symbol,
        side="BUY",
        order_type="MARKET",
        idempotency_key=order_data.idempotency_key,
        retry_count=0
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    # TODO: Trigger async execution via Celery/background task
    # from app.services.crypto_service import CryptoService
    # crypto_service = CryptoService(db)
    # await crypto_service.execute_order(order.id)

    return CryptoOrderResponse(
        id=order.id,
        total_usdt=order.total_usdt,
        status=order.status,
        exchange=order.exchange,
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        price=order.price,
        orig_qty=order.orig_qty,
        executed_qty=order.executed_qty,
        cummulative_quote_qty=order.cummulative_quote_qty,
        avg_price=order.avg_price,
        exchange_order_id=order.exchange_order_id,
        client_order_id=order.client_order_id,
        withdrawal_status=order.withdrawal_status,
        withdrawal_address=order.withdrawal_address,
        tx_hash=order.tx_hash,
        error_message=order.error_message,
        retry_count=order.retry_count,
        created_at=order.created_at.isoformat() if order.created_at else None,
        updated_at=order.updated_at.isoformat() if order.updated_at else None,
        submitted_at=order.submitted_at.isoformat() if order.submitted_at else None,
        filled_at=order.filled_at.isoformat() if order.filled_at else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None
    )


@router.get("/crypto/orders", response_model=List[CryptoOrderResponse])
async def list_crypto_orders(
    status: Optional[str] = Query(None, pattern=r"^(CREATED|SUBMITTING|SUBMITTED|PENDING|PARTIALLY_FILLED|FILLED|WITHDRAWING|WITHDRAWAL_PENDING|WITHDRAWAL_COMPLETED|COMPLETED|FAILED|CANCELLED|PARTIAL_FAILED)$"),
    exchange: Optional[str] = Query(None, pattern=r"^(binance|huobi)$"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List user's crypto orders with filters and pagination."""
    query = db.query(CryptoOrder).filter(CryptoOrder.user_id == current_user.id)

    if status:
        query = query.filter(CryptoOrder.status == status)
    if exchange:
        query = query.filter(CryptoOrder.exchange == exchange)
    if start_date:
        query = query.filter(CryptoOrder.created_at >= start_date)
    if end_date:
        query = query.filter(CryptoOrder.created_at <= end_date)

    total = query.count()
    orders = query.order_by(desc(CryptoOrder.created_at)).offset((page - 1) * page_size).limit(page_size).all()

    return [
        CryptoOrderResponse(
            id=o.id,
            total_usdt=o.total_usdt,
            status=o.status,
            exchange=o.exchange,
            symbol=o.symbol,
            side=o.side,
            order_type=o.order_type,
            price=o.price,
            orig_qty=o.orig_qty,
            executed_qty=o.executed_qty,
            cummulative_quote_qty=o.cummulative_quote_qty,
            avg_price=o.avg_price,
            exchange_order_id=o.exchange_order_id,
            client_order_id=o.client_order_id,
            withdrawal_status=o.withdrawal_status,
            withdrawal_address=o.withdrawal_address,
            tx_hash=o.tx_hash,
            error_message=o.error_message,
            retry_count=o.retry_count,
            created_at=o.created_at.isoformat() if o.created_at else None,
            updated_at=o.updated_at.isoformat() if o.updated_at else None,
            submitted_at=o.submitted_at.isoformat() if o.submitted_at else None,
            filled_at=o.filled_at.isoformat() if o.filled_at else None,
            completed_at=o.completed_at.isoformat() if o.completed_at else None
        )
        for o in orders
    ]


@router.get("/crypto/orders/{order_id}", response_model=CryptoOrderResponse)
async def get_crypto_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get single crypto order details with audit trail."""
    order = db.query(CryptoOrder).filter(CryptoOrder.id == order_id, CryptoOrder.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crypto order not found")

    return CryptoOrderResponse(
        id=order.id,
        total_usdt=order.total_usdt,
        status=order.status,
        exchange=order.exchange,
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        price=order.price,
        orig_qty=order.orig_qty,
        executed_qty=order.executed_qty,
        cummulative_quote_qty=order.cummulative_quote_qty,
        avg_price=order.avg_price,
        exchange_order_id=order.exchange_order_id,
        client_order_id=order.client_order_id,
        withdrawal_status=order.withdrawal_status,
        withdrawal_address=order.withdrawal_address,
        tx_hash=order.tx_hash,
        error_message=order.error_message,
        retry_count=order.retry_count,
        created_at=order.created_at.isoformat() if order.created_at else None,
        updated_at=order.updated_at.isoformat() if order.updated_at else None,
        submitted_at=order.submitted_at.isoformat() if order.submitted_at else None,
        filled_at=order.filled_at.isoformat() if order.filled_at else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None
    )


@router.post("/crypto/orders/{order_id}/retry", response_model=CryptoOrderResponse)
async def retry_crypto_order(
    order_id: int,
    retry_data: CryptoOrderRetry,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retry a failed or stuck crypto order."""
    order = db.query(CryptoOrder).filter(CryptoOrder.id == order_id, CryptoOrder.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crypto order not found")

    retryable_states = ["FAILED", "SUBMITTING", "WITHDRAWING", "WITHDRAWAL_PENDING"]
    if order.status not in retryable_states and not retry_data.force:
        raise HTTPException(
            status_code=400,
            detail=f"Order in {order.status} state is not retryable. Use force=true to override."
        )

    # Reset for retry
    order.status = "CREATED"
    order.error_message = None
    order.retry_count += 1

    db.commit()
    db.refresh(order)

    # TODO: Trigger async execution via Celery/background task
    # from app.services.crypto_service import CryptoService
    # crypto_service = CryptoService(db)
    # await crypto_service.execute_order(order.id)

    return CryptoOrderResponse(
        id=order.id,
        total_usdt=order.total_usdt,
        status=order.status,
        exchange=order.exchange,
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        price=order.price,
        orig_qty=order.orig_qty,
        executed_qty=order.executed_qty,
        cummulative_quote_qty=order.cummulative_quote_qty,
        avg_price=order.avg_price,
        exchange_order_id=order.exchange_order_id,
        client_order_id=order.client_order_id,
        withdrawal_status=order.withdrawal_status,
        withdrawal_address=order.withdrawal_address,
        tx_hash=order.tx_hash,
        error_message=order.error_message,
        retry_count=order.retry_count,
        created_at=order.created_at.isoformat() if order.created_at else None,
        updated_at=order.updated_at.isoformat() if order.updated_at else None,
        submitted_at=order.submitted_at.isoformat() if order.submitted_at else None,
        filled_at=order.filled_at.isoformat() if order.filled_at else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None
    )


@router.post("/crypto/orders/{order_id}/cancel", response_model=CryptoOrderResponse)
async def cancel_crypto_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Cancel a crypto order (only if in cancellable state)."""
    order = db.query(CryptoOrder).filter(CryptoOrder.id == order_id, CryptoOrder.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crypto order not found")

    cancellable_states = ["CREATED", "SUBMITTING", "SUBMITTED", "PENDING", "PARTIALLY_FILLED"]
    if order.status not in cancellable_states:
        raise HTTPException(
            status_code=400,
            detail=f"Order in {order.status} state cannot be cancelled"
        )

    order.status = "CANCELLED"
    db.commit()
    db.refresh(order)

    return CryptoOrderResponse(
        id=order.id,
        total_usdt=order.total_usdt,
        status=order.status,
        exchange=order.exchange,
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        price=order.price,
        orig_qty=order.orig_qty,
        executed_qty=order.executed_qty,
        cummulative_quote_qty=order.cummulative_quote_qty,
        avg_price=order.avg_price,
        exchange_order_id=order.exchange_order_id,
        client_order_id=order.client_order_id,
        withdrawal_status=order.withdrawal_status,
        withdrawal_address=order.withdrawal_address,
        tx_hash=order.tx_hash,
        error_message=order.error_message,
        retry_count=order.retry_count,
        created_at=order.created_at.isoformat() if order.created_at else None,
        updated_at=order.updated_at.isoformat() if order.updated_at else None,
        submitted_at=order.submitted_at.isoformat() if order.submitted_at else None,
        filled_at=order.filled_at.isoformat() if order.filled_at else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None
    )


@router.get("/crypto/orders/{order_id}/audit", response_model=List[dict])
async def get_crypto_order_audit(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get audit trail for a crypto order."""
    order = db.query(CryptoOrder).filter(CryptoOrder.id == order_id, CryptoOrder.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Crypto order not found")

    from app.core.models import CryptoOrderAuditLog
    logs = db.query(CryptoOrderAuditLog).filter(CryptoOrderAuditLog.crypto_order_id == order_id).order_by(CryptoOrderAuditLog.created_at).all()

    return [
        {
            "id": log.id,
            "from_state": log.from_state,
            "to_state": log.to_state,
            "trigger": log.trigger,
            "metadata": log.audit_metadata,
            "created_at": log.created_at.isoformat() if log.created_at else None
        }
        for log in logs
    ]