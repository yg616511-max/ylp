from app.core.enums import OrderStatus, TransferStatus
"""
Crypto Service - Complete Implementation
Integrates exchange clients, order state machine, retry logic, and idempotency.
"""

import asyncio
import logging
from decimal import Decimal
from typing import Any

from app.core.callbacks import CallbackRegistry, VerificationResult
from app.core.db import SessionLocal
from app.core.exchanges import (
    ExchangeError,
    ExchangeName,
    ExchangeService,
    OrderResponse,
    OrderSide,
    OrderType,
    WithdrawalResponse,
)
from app.core.models import CryptoOrder
from app.core.order_state import (
    CryptoOrderEvent,
    CryptoOrderState,
    get_order_service,
)
from app.core.retry import (
    InMemoryIdempotencyStore,
    RetryConfig,
    RetryExecutor,
    RetryPolicy,
    generate_idempotency_key,
)
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class CryptoService:
    """
    Complete crypto service with:
    - Exchange integration (Binance/Huobi)
    - Order state machine
    - Idempotent operations
    - Retry with exponential backoff
    - Automatic withdrawal after fill
    - Callback/webhook handling
    """

    def __init__(self, db: Session):
        self.db = db
        self.order_service = get_order_service(db)

        # Initialize exchange service
        self.exchange_service = ExchangeService(default_exchange=ExchangeName.BINANCE)

        # Retry executor with idempotency
        self.retry_executor = RetryExecutor(
            config=RetryConfig(
                max_attempts=3,
                base_delay=2.0,
                max_delay=30.0,
                policy=RetryPolicy.EXPONENTIAL,
                jitter=True,
            ),
            idempotency_store=InMemoryIdempotencyStore(),  # Use RedisIdempotencyStore in production
        )

        # Callback registry
        self.callback_registry = CallbackRegistry()

        # Background tasks
        self._monitor_task: asyncio.Task | None = None
        self._running = False

    async def initialize(self):
        """Initialize exchange connections and start background monitoring."""
        await self.exchange_service.initialize()
        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_orders())
        logger.info("CryptoService initialized")

    async def shutdown(self):
        """Graceful shutdown."""
        self._running = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        await self.exchange_service.close()
        logger.info("CryptoService shutdown complete")

    # ===================== Order Creation =====================

    async def create_order(
        self,
        user_id: int,
        usdc_amount: float,
        usdt_amount: float,
        wallet_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> CryptoOrder:
        """
        Create a new crypto purchase order.
        Uses idempotency key to prevent duplicate orders.
        """
        # Check idempotency
        if idempotency_key:
            existing = self.order_service.get_order_by_idempotency_key(idempotency_key)
            if existing:
                logger.info(
                    f"Idempotent order creation: returning existing order {existing.id}"
                )
                return existing

        # Generate idempotency key if not provided
        if not idempotency_key:
            idempotency_key = generate_idempotency_key(
                "order", str(user_id), str(usdc_amount), str(usdt_amount)
            )

        # Create order in database
        total_usdt = float(usdc_amount) + float(usdt_amount)
        order = self.order_service.create_order(
            user_id=user_id,
            usdc_amount=Decimal(str(usdc_amount)),
            usdt_amount=Decimal(str(usdt_amount)),
            wallet_id=wallet_id,
            idempotency_key=idempotency_key,
        )

        # Set total_usdt
        order.total_usdt = total_usdt
        self.db.commit()
        self.db.refresh(order)

        logger.info(
            f"Created crypto order {order.id} for user {user_id}: {usdc_amount} USDC + {usdt_amount} USDT"
        )
        return order

    # ===================== Order Execution =====================

    async def execute_order(
        self,
        order_id: int,
        exchange: ExchangeName = None,
        symbol: str = "USDCUSDT",
        auto_withdraw: bool = True,
        target_address: str | None = None,
        target_network: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute complete order flow:
        1. Submit to exchange (with retry + idempotency)
        2. Wait for fill
        3. Auto-withdraw to target address (if enabled)
        4. Update order state machine
        """
        order = self.order_service.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        if order.status != CryptoOrderState.CREATED.value:
            raise ValueError(
                f"Order {order_id} cannot be executed from state: {order.status}"
            )

        # Get target address from config if not provided
        if auto_withdraw and not target_address:
            target_address = await self._get_configured_receive_address()
            target_network = target_network or "ERC20"  # Default to Ethereum

        # Generate idempotency keys
        client_order_id = f"ylpay-{order.idempotency_key}"
        withdraw_order_id = f"ylpay-withdraw-{order.idempotency_key}"

        try:
            # Step 1: Submit order to exchange
            await self.order_service.submit_to_exchange(order_id)

            # Step 2: Place order on exchange with retry
            quote_qty = order.usdc_amount + order.usdt_amount  # Total in USDT
            exchange_order = await self.retry_executor.execute(
                self.exchange_service.place_order_idempotent,
                symbol=symbol,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quote_qty=quote_qty,
                client_order_id=client_order_id,
                exchange=exchange,
                max_retries=3,
            )

            logger.info(f"Exchange order placed: {exchange_order.orderId}")

            # Step 3: Wait for fill (poll with timeout)
            filled_order = await self._wait_for_fill(
                symbol=symbol,
                client_order_id=client_order_id,
                exchange=exchange,
                timeout=300,  # 5 minutes
            )

            # Step 4: Mark as filled in state machine
            await self.order_service.mark_filled(order_id, filled_order.executedQty)

            # Step 5: Auto-withdraw if enabled
            if auto_withdraw and target_address:
                withdrawal = await self._execute_withdrawal(
                    order_id=order_id,
                    coin=self._extract_base_coin(symbol),
                    address=target_address,
                    amount=filled_order.executedQty,
                    network=target_network,
                    withdraw_order_id=withdraw_order_id,
                    exchange=exchange,
                )
                return {
                    "order": filled_order,
                    "withdrawal": withdrawal,
                    "status": "completed",
                }

            return {"order": filled_order, "withdrawal": None, "status": "filled"}

        except Exception as e:
            logger.error(f"Order execution failed for {order_id}: {e}")
            await self.order_service.mark_failed(order_id, str(e))
            raise

    async def _wait_for_fill(
        self,
        symbol: str,
        client_order_id: str,
        exchange: ExchangeName,
        timeout: int = 300,
    ) -> OrderResponse:
        """Poll for order fill with timeout."""
        client = self.exchange_service._get_client(exchange)
        start_time = time.time()

        while time.time() - start_time < timeout:
            await asyncio.sleep(2)
            order = await client.get_order(symbol, client_order_id=client_order_id)

            if order.status == OrderStatus.FILLED:
                return order
            elif order.status in (
                OrderStatus.CANCELED,
                OrderStatus.REJECTED,
                OrderStatus.EXPIRED,
            ):
                raise ExchangeError(f"Order ended with status: {order.status}")

        raise ExchangeError(f"Order fill timeout after {timeout}s")

    async def _execute_withdrawal(
        self,
        order_id: int,
        coin: str,
        address: str,
        amount: Decimal,
        network: str,
        withdraw_order_id: str,
        exchange: ExchangeName,
    ) -> WithdrawalResponse:
        """Execute withdrawal with state machine transitions."""
        # Initiate withdrawal in state machine
        await self.order_service.initiate_withdrawal(order_id, withdraw_order_id)

        # Execute withdrawal with retry
        withdrawal = await self.retry_executor.execute(
            self.exchange_service.withdraw_idempotent,
            coin=coin,
            address=address,
            amount=amount,
            network=network,
            withdraw_order_id=withdraw_order_id,
            exchange=exchange,
            max_retries=3,
        )

        logger.info(f"Withdrawal initiated: {withdrawal.id}")

        # Wait for withdrawal confirmation (poll)
        confirmed_withdrawal = await self._wait_for_withdrawal_confirmation(
            coin=coin,
            withdraw_order_id=withdraw_order_id,
            exchange=exchange,
            timeout=600,  # 10 minutes
        )

        # Confirm in state machine
        await self.order_service.confirm_withdrawal(order_id, confirmed_withdrawal.txId)

        return confirmed_withdrawal

    async def _wait_for_withdrawal_confirmation(
        self,
        coin: str,
        withdraw_order_id: str,
        exchange: ExchangeName,
        timeout: int = 600,
    ) -> WithdrawalResponse:
        """Poll for withdrawal confirmation."""
        client = self.exchange_service._get_client(exchange)
        start_time = time.time()

        while time.time() - start_time < timeout:
            await asyncio.sleep(10)  # Longer interval for withdrawals
            history = await client.get_withdrawal_history(coin=coin)

            for w in history:
                if w.id == withdraw_order_id or (
                    w.txId and w.txId == withdraw_order_id
                ):
                    if w.status == TransferStatus.COMPLETED:
                        return w
                    elif w.status == TransferStatus.FAILED:
                        raise ExchangeError(f"Withdrawal failed: {w.id}")

        raise ExchangeError(f"Withdrawal confirmation timeout after {timeout}s")

    def _extract_base_coin(self, symbol: str) -> str:
        """Extract base coin from symbol (e.g., USDCUSDT -> USDC)."""
        for base in ["USDC", "USDT", "BTC", "ETH", "BNB"]:
            if symbol.startswith(base):
                return base
        return symbol.replace("USDT", "").replace("USDC", "")

    async def _get_configured_receive_address(self) -> str:
        """Get configured receive address from database/config."""
        # This would query a config table
        # For now, return from environment
        import os

        return os.getenv(
            "RECEIVE_ADDRESS", "0x0000000000000000000000000000000000000000"
        )

    # ===================== Callback Handling =====================

    async def handle_exchange_callback(
        self, provider: str, headers: dict[str, str], body: bytes
    ) -> VerificationResult:
        """Handle exchange callback/webhook."""
        try:
            result = await self.callback_registry.verify(provider, headers, body)
            payload = result.payload

            # Process based on event type
            if provider == "binance":
                await self._process_binance_callback(payload)
            elif provider == "huobi":
                await self._process_huobi_callback(payload)

            return result

        except Exception as e:
            logger.error(f"Callback processing failed for {provider}: {e}")
            raise

    async def _process_binance_callback(self, payload: dict):
        """Process Binance webhook events."""
        event_type = payload.get("eventType")

        if event_type == "ORDER_TRADE_UPDATE":
            order_data = payload.get("orderData", {})
            client_order_id = order_data.get("c")  # clientOrderId
            status = order_data.get("X")  # executionType

            if client_order_id and client_order_id.startswith("ylpay-"):
                order_id = client_order_id.replace("ylpay-", "")
                await self._handle_order_update(order_id, status, payload)

        elif event_type == "WITHDRAWAL_UPDATE":
            withdrawal_data = payload.get("withdrawalData", {})
            withdraw_id = withdrawal_data.get("id")
            status = withdrawal_data.get("status")

            if withdraw_id and str(withdraw_id).startswith("ylpay-withdraw-"):
                await self._handle_withdrawal_update(withdraw_id, status, payload)

    async def _process_huobi_callback(self, payload: dict):
        """Process Huobi webhook events."""
        topic = payload.get("topic")
        data = payload.get("data", {})

        if topic == "order.update":
            data.get("order-id")
            state = data.get("state")
            client_order_id = data.get("client-order-id")

            if client_order_id and client_order_id.startswith("ylpay-"):
                await self._handle_order_update(client_order_id, state, data)

    async def _handle_order_update(
        self, client_order_id: str, status: str, raw_data: dict
    ):
        """Handle order status update from exchange."""
        # Map exchange status to our events
        status_map = {
            "FILLED": CryptoOrderEvent.FILL,
            "PARTIALLY_FILLED": CryptoOrderEvent.PARTIAL_FILL,
            "CANCELED": CryptoOrderEvent.CANCEL,
            "REJECTED": CryptoOrderEvent.FAIL,
            "EXPIRED": CryptoOrderEvent.TIMEOUT,
        }

        event = status_map.get(status)
        if not event:
            logger.warning(f"Unknown order status: {status}")
            return

        # Find order by client_order_id
        order = (
            self.db.query(CryptoOrder)
            .filter(
                CryptoOrder.idempotency_key == client_order_id.replace("ylpay-", "")
            )
            .first()
        )

        if order:
            try:
                await self.order_service.execute_transition(order, event, raw_data)
            except Exception as e:
                logger.error(f"Failed to process order update: {e}")

    async def _handle_withdrawal_update(
        self, withdraw_id: str, status: str, raw_data: dict
    ):
        """Handle withdrawal status update from exchange."""
        status_map = {
            "COMPLETED": CryptoOrderEvent.WITHDRAWAL_CONFIRMED,
            "FAILED": CryptoOrderEvent.FAIL,
        }

        event = status_map.get(status)
        if not event:
            return

        # Find order by withdrawal id
        order = (
            self.db.query(CryptoOrder)
            .filter(CryptoOrder.withdrawal_id == withdraw_id)
            .first()
        )

        if order:
            try:
                await self.order_service.execute_transition(order, event, raw_data)
            except Exception as e:
                logger.error(f"Failed to process withdrawal update: {e}")

    # ===================== Query Methods =====================

    def get_order(self, order_id: int) -> CryptoOrder | None:
        return self.order_service.get_order(order_id)

    def get_user_orders(
        self, user_id: int, states: list[CryptoOrderState] | None = None
    ) -> list[CryptoOrder]:
        return self.order_service.get_user_orders(user_id, states)

    def get_active_orders(self) -> list[CryptoOrder]:
        return self.order_service.get_active_orders()

    def get_order_audit_logs(self, order_id: int) -> list:
        """Get audit logs for an order."""
        from app.core.models import CryptoOrderAuditLog

        return (
            self.db.query(CryptoOrderAuditLog)
            .filter(CryptoOrderAuditLog.order_id == order_id)
            .order_by(CryptoOrderAuditLog.created_at)
            .all()
        )

    # ===================== Monitoring =====================

    async def _monitor_orders(self):
        """Background task to monitor active orders for timeouts."""
        while self._running:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self.order_service.check_timeouts(timeout_minutes=30)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Order monitoring error: {e}")

    # ===================== Utility =====================

    async def get_balances(self, exchange: ExchangeName = None) -> list:
        """Get exchange account balances."""
        client = self.exchange_service._get_client(exchange)
        return await client.get_balances()

    async def get_deposit_address(
        self, coin: str, network: str | None = None, exchange: ExchangeName = None
    ):
        """Get deposit address for a coin."""
        client = self.exchange_service._get_client(exchange)
        return await client.get_deposit_address(coin, network)


# Import time module
import time
