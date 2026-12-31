"""
Crypto API Routes
Complete implementation with order creation, execution, callbacks, and monitoring.
"""

import uuid
from datetime import datetime
from typing import Any

from app.core.db import SessionLocal
from app.core.exchanges import ExchangeName
from app.core.models import CryptoOrder
from app.core.order_state import CryptoOrderState, StateTransitionError
from app.core.security import get_current_user
from app.services.crypto_service import CryptoService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, validator
from sqlalchemy.orm import Session

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_crypto_service(db: Session = Depends(get_db)) -> CryptoService:
    return CryptoService(db)


# ===================== Request/Response Models =====================


class PurchaseRequest(BaseModel):
    usdc_amount: float = Field(..., gt=0, description="USDC amount to purchase")
    usdt_amount: float = Field(..., ge=0, description="USDT amount to purchase")
    wallet_id: int | None = Field(None, description="Wallet ID to use for payment")
    symbol: str = Field(
        "USDCUSDT", description="Trading symbol (e.g., USDCUSDT, USDTUSDC)"
    )
    auto_withdraw: bool = Field(
        True, description="Automatically withdraw to configured address"
    )
    target_address: str | None = Field(
        None, description="Override target withdrawal address"
    )
    target_network: str | None = Field(
        None, description="Target network (ERC20, TRC20, BEP20, etc.)"
    )
    idempotency_key: str | None = Field(
        None, description="Idempotency key for safe retries"
    )

    @validator("usdc_amount", "usdt_amount")
    def validate_amounts(cls, v):
        if v < 0:
            raise ValueError("Amount must be positive")
        return v


class CryptoOrderCreateRequest(BaseModel):
    """Create crypto order directly (for testing and simple use cases)."""

    total_usdt: str = Field(..., description="Total USDT amount as string")
    payment_method: str = Field(
        ..., pattern=r"^(card|wallet)$", description="Payment method: card or wallet"
    )
    payment_method_id: int = Field(..., description="Card or wallet ID")
    exchange: str = Field("binance", description="Exchange name")
    symbol: str = Field("USDT/USDT", description="Trading symbol")
    side: str = Field("BUY", description="Order side")
    order_type: str = Field("MARKET", description="Order type")
    idempotency_key: str | None = Field(None, description="Idempotency key")


class PurchaseResponse(BaseModel):
    order_id: int
    status: str
    idempotency_key: str
    message: str


class OrderStatusResponse(BaseModel):
    order_id: int
    id: int  # Alias for backward compatibility
    user_id: int
    usdc_amount: float
    usdt_amount: float
    total_usdt: float
    status: str
    exchange: str | None = None
    symbol: str | None = None
    side: str | None = None
    order_type: str | None = None
    exchange_order_id: str | None = None
    withdrawal_id: str | None = None
    tx_hash: str | None = None
    filled_qty: float | None = None
    avg_price: float | None = None
    retry_count: int = 0
    created_at: str
    updated_at: str | None = None
    completed_at: str | None = None
    idempotency_key: str | None = None


class OrderListResponse(BaseModel):
    orders: list[OrderStatusResponse]
    total: int


class WithdrawalStatusResponse(BaseModel):
    withdrawal_id: str
    coin: str
    address: str
    amount: float
    network: str | None
    status: str
    tx_hash: str | None
    fee: float | None
    created_at: int
    completed_at: int | None


class CallbackRequest(BaseModel):
    """Generic callback payload."""


# ===================== Routes =====================


@router.post(
    "/purchase", response_model=PurchaseResponse, status_code=status.HTTP_201_CREATED
)
async def purchase_crypto(
    request: PurchaseRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """
    Create and execute a crypto purchase order.
    - Creates order with idempotency protection
    - Submits to exchange (Binance/Huobi)
    - Waits for fill
    - Auto-withdraws to configured address
    - Updates state machine throughout
    """
    try:
        # Generate idempotency key if not provided
        idempotency_key = (
            request.idempotency_key or f"user-{current_user.id}-{uuid.uuid4().hex[:16]}"
        )

        # Create order
        order = await crypto_service.create_order(
            user_id=current_user.id,
            usdc_amount=request.usdc_amount,
            usdt_amount=request.usdt_amount,
            wallet_id=request.wallet_id,
            idempotency_key=idempotency_key,
        )

        # Execute in background (non-blocking for API response)
        background_tasks.add_task(
            _execute_order_background,
            crypto_service,
            order.id,
            request.symbol,
            request.auto_withdraw,
            request.target_address,
            request.target_network,
        )

        return PurchaseResponse(
            order_id=order.id,
            status=order.status,
            idempotency_key=idempotency_key,
            message="Order created and queued for execution",
        )

    except Exception as e:
        logger.error(f"Purchase failed for user {current_user.id}: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post(
    "/orders", response_model=OrderStatusResponse, status_code=status.HTTP_201_CREATED
)
async def create_crypto_order(
    request: CryptoOrderCreateRequest,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """
    Create a crypto order directly.
    - Creates order with idempotency protection
    - Returns order details (execution is manual or via retry)
    """
    try:
        # Validate amount
        total_usdt = float(request.total_usdt)
        if total_usdt <= 0:
            raise HTTPException(status_code=422, detail="Amount must be positive")

        # Generate idempotency key if not provided
        idempotency_key = (
            request.idempotency_key or f"user-{current_user.id}-{uuid.uuid4().hex[:16]}"
        )

        # Check for existing order with same idempotency key
        existing = crypto_service.order_service.get_order_by_idempotency_key(
            idempotency_key
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Order {existing.id} with this idempotency key already exists",
            )

        # Validate payment method exists
        if request.payment_method == "card":
            from app.core.models import Card

            payment_method = (
                crypto_service.db.query(Card)
                .filter(
                    Card.id == request.payment_method_id,
                    Card.user_id == current_user.id,
                )
                .first()
            )
            if not payment_method:
                raise HTTPException(status_code=404, detail="Card not found")
        elif request.payment_method == "wallet":
            from app.core.models import Wallet

            payment_method = (
                crypto_service.db.query(Wallet)
                .filter(
                    Wallet.id == request.payment_method_id,
                    Wallet.user_id == current_user.id,
                )
                .first()
            )
            if not payment_method:
                raise HTTPException(status_code=404, detail="Wallet not found")
        else:
            raise HTTPException(status_code=422, detail="Invalid payment method")

        # Create order
        order = await crypto_service.create_order(
            user_id=current_user.id,
            usdc_amount=0,  # Not used for direct orders
            usdt_amount=total_usdt,
            wallet_id=None,  # Payment method handled separately
            idempotency_key=idempotency_key,
        )

        # Update order with additional details from request
        order.exchange = request.exchange
        order.symbol = request.symbol
        order.side = request.side
        order.order_type = request.order_type
        order.idempotency_key = idempotency_key
        order.total_usdt = total_usdt
        # Store payment method info in tx_metadata
        from app.core.utils.crypto import encrypt_sensitive

        order.tx_metadata = encrypt_sensitive(
            f'{{"payment_method": "{request.payment_method}", "payment_method_id": {request.payment_method_id}}}'
        )

        # Save updated order
        crypto_service.db.commit()
        crypto_service.db.refresh(order)

        return _order_to_response(order)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create order failed for user {current_user.id}: {e}")
        raise HTTPException(status_code=400, detail=str(e))


async def _execute_order_background(
    crypto_service: CryptoService,
    order_id: int,
    symbol: str,
    auto_withdraw: bool,
    target_address: str | None,
    target_network: str | None,
):
    """Background task for order execution."""
    try:
        await crypto_service.initialize()
        result = await crypto_service.execute_order(
            order_id=order_id,
            symbol=symbol,
            auto_withdraw=auto_withdraw,
            target_address=target_address,
            target_network=target_network,
        )
        logger.info(f"Order {order_id} executed successfully: {result}")
    except Exception as e:
        logger.error(f"Background execution failed for order {order_id}: {e}")
    finally:
        await crypto_service.shutdown()


@router.get("/orders", response_model=OrderListResponse)
async def list_orders(
    status_filter: str | None = None,
    exchange: str | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """List user's crypto orders with optional status filter."""
    try:
        states = None
        if status_filter:
            try:
                states = [CryptoOrderState(status_filter)]
            except ValueError:
                raise HTTPException(
                    status_code=400, detail=f"Invalid status: {status_filter}"
                )

        orders = crypto_service.get_user_orders(current_user.id, states)

        # Filter by exchange if provided
        if exchange:
            orders = [o for o in orders if o.exchange == exchange]

        total = len(orders)
        orders = orders[offset : offset + limit]

        return OrderListResponse(
            orders=[_order_to_response(o) for o in orders], total=total
        )
    except Exception as e:
        logger.error(f"List orders failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/orders/{order_id}", response_model=OrderStatusResponse)
async def get_order(
    order_id: int,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Get order details by ID."""
    order = crypto_service.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return _order_to_response(order)


class RetryOrderRequest(BaseModel):
    force: bool = False


@router.post("/orders/{order_id}/retry", response_model=OrderStatusResponse)
async def retry_order(
    order_id: int,
    request: RetryOrderRequest,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Retry a failed/expired/cancelled order. Use force=true to retry from any state."""
    order = crypto_service.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    retryable_states = [
        CryptoOrderState.FAILED.value,
        CryptoOrderState.EXPIRED.value,
        CryptoOrderState.CANCELLED.value,
    ]

    if order.status not in retryable_states:
        if not request.force:
            raise HTTPException(
                status_code=400,
                detail=f"Order in state '{order.status}' is not retryable. Use force=true to override.",
            )
        # Force retry: directly reset to CREATED state
        order.status = CryptoOrderState.CREATED.value
        order.retry_count += 1
        order.exchange_order_id = None
        order.withdrawal_id = None
        order.tx_hash = None
        order.error_message = None
        order.updated_at = datetime.utcnow()
        crypto_service.db.commit()
        crypto_service.db.refresh(order)
        return _order_to_response(order)

    try:
        # Just do the state transition without exchange initialization
        order = await crypto_service.order_service.retry_order(order_id)
        return _order_to_response(order)
    except Exception as e:
        logger.error(f"Retry failed for order {order_id}: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/orders/{order_id}/cancel", response_model=OrderStatusResponse)
async def cancel_order(
    order_id: int,
    reason: str | None = None,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Cancel an active order."""
    order = crypto_service.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Cannot cancel terminal states
    terminal_states = [
        CryptoOrderState.COMPLETED.value,
        CryptoOrderState.CANCELLED.value,
        CryptoOrderState.FAILED.value,
        CryptoOrderState.EXPIRED.value,
    ]
    if order.status in terminal_states:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order in terminal state: {order.status}",
        )

    try:
        order = await crypto_service.order_service.cancel_order(order_id, reason)
        return _order_to_response(order)
    except StateTransitionError:
        raise HTTPException(
            status_code=400, detail="Order in current state cannot be cancelled"
        )
    except Exception as e:
        logger.error(f"Cancel failed for order {order_id}: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/orders/{order_id}/audit", response_model=list[dict[str, Any]])
async def get_order_audit(
    order_id: int,
    current_user=Depends(get_current_user),
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Get audit trail for an order."""
    order = crypto_service.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    audit_logs = crypto_service.get_order_audit_logs(order_id)
    return [
        {
            "id": log.id,
            "from_state": log.from_state if log.from_state else None,
            "to_state": log.to_state.upper() if log.to_state else None,
            "event": log.trigger,
            "metadata": log.audit_metadata,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in audit_logs
    ]


# ===================== Exchange Callbacks =====================


@router.post("/callbacks/{provider}")
async def exchange_callback(
    provider: str,
    request: Request,
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """
    Handle exchange callbacks/webhooks.
    Supported providers: binance, huobi, wechat, alipay, unionpay
    """
    try:
        body = await request.body()
        headers = dict(request.headers)

        result = await crypto_service.handle_exchange_callback(provider, headers, body)

        return {
            "status": "success",
            "provider": result.provider,
            "event_type": result.event_type,
            "verified_at": result.verified_at,
        }

    except Exception as e:
        logger.error(f"Callback error for {provider}: {e}")
        raise HTTPException(status_code=400, detail=str(e))


# ===================== Account Info =====================


@router.get("/balances")
async def get_balances(
    exchange: str | None = None,
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Get exchange account balances."""
    try:
        await crypto_service.initialize()
        ex = ExchangeName(exchange) if exchange else None
        balances = await crypto_service.get_balances(ex)
        await crypto_service.shutdown()

        return [
            {
                "asset": b.asset,
                "free": str(b.free),
                "locked": str(b.locked),
                "total": str(b.total),
            }
            for b in balances
        ]
    except Exception as e:
        logger.error(f"Get balances failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/deposit-address")
async def get_deposit_address(
    coin: str,
    network: str | None = None,
    exchange: str | None = None,
    crypto_service: CryptoService = Depends(get_crypto_service),
):
    """Get deposit address for a coin."""
    try:
        await crypto_service.initialize()
        ex = ExchangeName(exchange) if exchange else None
        address = await crypto_service.get_deposit_address(coin, network, ex)
        await crypto_service.shutdown()

        return {
            "coin": address.coin,
            "address": address.address,
            "tag": address.tag,
            "network": address.network,
        }
    except Exception as e:
        logger.error(f"Get deposit address failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))


# ===================== Helper Functions =====================


def _order_to_response(order: CryptoOrder) -> OrderStatusResponse:
    """Convert CryptoOrder model to response."""
    return OrderStatusResponse(
        order_id=order.id,
        id=order.id,
        user_id=order.user_id,
        usdc_amount=float(order.usdc_amount),
        usdt_amount=float(order.usdt_amount),
        total_usdt=float(order.total_usdt),
        status=order.status.upper(),
        exchange=getattr(order, "exchange", None),
        symbol=getattr(order, "symbol", None),
        side=getattr(order, "side", None),
        order_type=getattr(order, "order_type", None),
        exchange_order_id=getattr(order, "exchange_order_id", None),
        withdrawal_id=getattr(order, "withdrawal_id", None),
        tx_hash=order.tx_hash,
        filled_qty=None,  # Would need to fetch from exchange
        avg_price=None,
        retry_count=order.retry_count,
        created_at=order.created_at.isoformat() if order.created_at else None,
        updated_at=order.updated_at.isoformat()
        if hasattr(order, "updated_at") and order.updated_at
        else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None,
        idempotency_key=getattr(order, "idempotency_key", None),
    )


# Import logger
import logging

logger = logging.getLogger(__name__)
