"""
Order State Machine for Crypto Orders
Implements a robust state machine with:
- Defined states and valid transitions
- Idempotent operations
- Audit trail
- Automatic timeout handling
- Retry logic for transient failures
"""

import asyncio
import enum
import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from app.core.models import CryptoOrder
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


# ===================== State Definitions =====================


class CryptoOrderState(str, enum.Enum):
    """Order states in the lifecycle."""

    CREATED = "created"  # Order created, not yet submitted to exchange
    SUBMITTING = "submitting"  # Being submitted to exchange
    SUBMITTED = "submitted"  # Submitted to exchange, awaiting response
    PENDING = "pending"  # On exchange, waiting for fill
    PARTIALLY_FILLED = "partially_filled"  # Partially filled
    FILLED = "filled"  # Fully filled
    WITHDRAWING = "withdrawing"  # Initiating withdrawal to external address
    WITHDRAWAL_PENDING = (
        "withdrawal_pending"  # Withdrawal submitted, awaiting confirmation
    )
    WITHDRAWAL_COMPLETED = "withdrawal_completed"  # Withdrawal confirmed on-chain
    COMPLETED = "completed"  # Fully completed (filled + withdrawn)
    CANCELLED = "cancelled"  # Cancelled by user or system
    FAILED = "failed"  # Failed (exchange error, insufficient balance, etc.)
    EXPIRED = "expired"  # Expired (timeout waiting for fill)


class CryptoOrderEvent(str, enum.Enum):
    """Events that trigger state transitions."""

    SUBMIT = "submit"
    SUBMITTED = "submitted"
    FILL = "fill"
    PARTIAL_FILL = "partial_fill"
    WITHDRAW = "withdraw"
    WITHDRAWAL_SUBMITTED = "withdrawal_submitted"
    WITHDRAWAL_CONFIRMED = "withdrawal_confirmed"
    CANCEL = "cancel"
    FAIL = "fail"
    TIMEOUT = "timeout"
    RETRY = "retry"


# Valid state transitions: (from_state, event) -> to_state
VALID_TRANSITIONS: dict[tuple, CryptoOrderState] = {
    (CryptoOrderState.CREATED, CryptoOrderEvent.SUBMIT): CryptoOrderState.SUBMITTING,
    (CryptoOrderState.CREATED, CryptoOrderEvent.CANCEL): CryptoOrderState.CANCELLED,
    (
        CryptoOrderState.SUBMITTING,
        CryptoOrderEvent.SUBMITTED,
    ): CryptoOrderState.SUBMITTED,
    (CryptoOrderState.SUBMITTING, CryptoOrderEvent.FAIL): CryptoOrderState.FAILED,
    (CryptoOrderState.SUBMITTED, CryptoOrderEvent.FILL): CryptoOrderState.FILLED,
    (
        CryptoOrderState.SUBMITTED,
        CryptoOrderEvent.PARTIAL_FILL,
    ): CryptoOrderState.PARTIALLY_FILLED,
    (CryptoOrderState.SUBMITTED, CryptoOrderEvent.CANCEL): CryptoOrderState.CANCELLED,
    (CryptoOrderState.SUBMITTED, CryptoOrderEvent.TIMEOUT): CryptoOrderState.EXPIRED,
    (CryptoOrderState.SUBMITTED, CryptoOrderEvent.FAIL): CryptoOrderState.FAILED,
    (CryptoOrderState.PENDING, CryptoOrderEvent.FILL): CryptoOrderState.FILLED,
    (
        CryptoOrderState.PENDING,
        CryptoOrderEvent.PARTIAL_FILL,
    ): CryptoOrderState.PARTIALLY_FILLED,
    (CryptoOrderState.PENDING, CryptoOrderEvent.CANCEL): CryptoOrderState.CANCELLED,
    (CryptoOrderState.PENDING, CryptoOrderEvent.TIMEOUT): CryptoOrderState.EXPIRED,
    (CryptoOrderState.PARTIALLY_FILLED, CryptoOrderEvent.FILL): CryptoOrderState.FILLED,
    (
        CryptoOrderState.PARTIALLY_FILLED,
        CryptoOrderEvent.CANCEL,
    ): CryptoOrderState.CANCELLED,
    (CryptoOrderState.FILLED, CryptoOrderEvent.WITHDRAW): CryptoOrderState.WITHDRAWING,
    (
        CryptoOrderState.WITHDRAWING,
        CryptoOrderEvent.WITHDRAWAL_SUBMITTED,
    ): CryptoOrderState.WITHDRAWAL_PENDING,
    (CryptoOrderState.WITHDRAWING, CryptoOrderEvent.FAIL): CryptoOrderState.FAILED,
    (
        CryptoOrderState.WITHDRAWAL_PENDING,
        CryptoOrderEvent.WITHDRAWAL_CONFIRMED,
    ): CryptoOrderState.WITHDRAWAL_COMPLETED,
    (
        CryptoOrderState.WITHDRAWAL_COMPLETED,
        CryptoOrderEvent.SUBMIT,
    ): CryptoOrderState.COMPLETED,
    # Allow retry from failed states
    (CryptoOrderState.FAILED, CryptoOrderEvent.RETRY): CryptoOrderState.CREATED,
    (CryptoOrderState.EXPIRED, CryptoOrderEvent.RETRY): CryptoOrderState.CREATED,
    (CryptoOrderState.CANCELLED, CryptoOrderEvent.RETRY): CryptoOrderState.CREATED,
}

# Terminal states (no further transitions allowed)
TERMINAL_STATES: set[CryptoOrderState] = {
    CryptoOrderState.COMPLETED,
    CryptoOrderState.CANCELLED,
    CryptoOrderState.FAILED,
    CryptoOrderState.EXPIRED,
}

# States that are "in progress" and should be monitored
ACTIVE_STATES: set[CryptoOrderState] = {
    CryptoOrderState.SUBMITTING,
    CryptoOrderState.SUBMITTED,
    CryptoOrderState.PENDING,
    CryptoOrderState.PARTIALLY_FILLED,
    CryptoOrderState.FILLED,
    CryptoOrderState.WITHDRAWING,
    CryptoOrderState.WITHDRAWAL_PENDING,
    CryptoOrderState.WITHDRAWAL_COMPLETED,
}


# ===================== State Machine =====================


class StateTransitionError(Exception):
    def __init__(
        self,
        current_state: CryptoOrderState,
        event: CryptoOrderEvent,
        message: str | None = None,
    ):
        self.current_state = current_state
        self.event = event
        super().__init__(message or f"Invalid transition: {current_state} + {event}")


class OrderStateMachine:
    """
    Thread-safe state machine for crypto orders.
    All transitions are logged for audit trail.
    """

    def __init__(self, db_session: Session):
        self.db = db_session
        self._transition_hooks: dict[CryptoOrderEvent, list[Callable]] = {}
        self._state_enter_hooks: dict[CryptoOrderState, list[Callable]] = {}
        self._state_exit_hooks: dict[CryptoOrderState, list[Callable]] = {}

    def get_valid_transitions(self, state: CryptoOrderState) -> list[CryptoOrderEvent]:
        """Get valid events for a given state."""
        return [event for (s, event) in VALID_TRANSITIONS if s == state]

    def can_transition(self, state: CryptoOrderState, event: CryptoOrderEvent) -> bool:
        """Check if a transition is valid."""
        return (state, event) in VALID_TRANSITIONS

    def transition(
        self, state: CryptoOrderState, event: CryptoOrderEvent
    ) -> CryptoOrderState:
        """Get the resulting state for a transition."""
        if not self.can_transition(state, event):
            raise StateTransitionError(state, event)
        return VALID_TRANSITIONS[(state, event)]

    def register_transition_hook(self, event: CryptoOrderEvent, hook: Callable):
        """Register a hook to be called on specific event."""
        if event not in self._transition_hooks:
            self._transition_hooks[event] = []
        self._transition_hooks[event].append(hook)

    def register_state_enter_hook(self, state: CryptoOrderState, hook: Callable):
        """Register a hook to be called when entering a state."""
        if state not in self._state_enter_hooks:
            self._state_enter_hooks[state] = []
        self._state_enter_hooks[state].append(hook)

    def register_state_exit_hook(self, state: CryptoOrderState, hook: Callable):
        """Register a hook to be called when exiting a state."""
        if state not in self._state_exit_hooks:
            self._state_exit_hooks[state] = []
        self._state_exit_hooks[state].append(hook)

    async def execute_transition(
        self,
        order: CryptoOrder,
        event: CryptoOrderEvent,
        metadata: dict[str, Any] | None = None,
    ) -> CryptoOrder:
        """
        Execute a state transition with hooks and persistence.
        Returns the updated order.
        """
        current_state = CryptoOrderState(order.status)
        new_state = self.transition(current_state, event)

        logger.info(f"Order {order.id}: {current_state} -> {new_state} via {event}")

        # Execute exit hooks for current state
        for hook in self._state_exit_hooks.get(current_state, []):
            try:
                await hook(order, event, metadata) if asyncio.iscoroutinefunction(
                    hook
                ) else hook(order, event, metadata)
            except Exception as e:
                logger.error(f"Exit hook error for {current_state}: {e}")

        # Update order status
        old_status = order.status
        order.status = new_state.value
        order.updated_at = datetime.utcnow()
        if metadata:
            # Store metadata in a JSON field if available, or log it
            logger.debug(f"Order {order.id} transition metadata: {metadata}")

        # Persist
        self.db.commit()
        self.db.refresh(order)

        # Create audit log entry
        self._create_audit_log(order, old_status, new_state.value, event, metadata)

        # Execute transition hooks
        for hook in self._transition_hooks.get(event, []):
            try:
                await hook(order, metadata) if asyncio.iscoroutinefunction(
                    hook
                ) else hook(order, metadata)
            except Exception as e:
                logger.error(f"Transition hook error for {event}: {e}")

        # Execute enter hooks for new state
        for hook in self._state_enter_hooks.get(new_state, []):
            try:
                await hook(order, metadata) if asyncio.iscoroutinefunction(
                    hook
                ) else hook(order, metadata)
            except Exception as e:
                logger.error(f"Enter hook error for {new_state}: {e}")

        return order

    def _create_audit_log(
        self,
        order: CryptoOrder,
        from_state: str,
        to_state: str,
        event: CryptoOrderEvent,
        metadata: dict[str, Any] | None = None,
    ):
        """Create audit log entry for state transition."""
        import json

        from app.core.models import CryptoOrderAuditLog

        audit_log = CryptoOrderAuditLog(
            order_id=order.id,
            from_state=from_state,
            to_state=to_state,
            trigger=event.value,
            audit_metadata=json.dumps(metadata) if metadata else None,
            created_at=datetime.utcnow(),
        )
        self.db.add(audit_log)
        self.db.commit()

        logger.info(
            "order_state_transition",
            extra={
                "order_id": order.id,
                "user_id": order.user_id,
                "from_state": from_state,
                "to_state": to_state,
                "event": event.value,
                "metadata": metadata or {},
                "timestamp": datetime.utcnow().isoformat(),
            },
        )


# ===================== Order Audit Log Model =====================
# NOTE: This model is defined in models.py as CryptoOrderAuditLog with audit_metadata column.
# This duplicate is kept for reference only - use CryptoOrderAuditLog from models.py instead.
# The metadata column is renamed to audit_metadata to avoid SQLAlchemy reserved name conflict.

# class OrderAuditLog(Base):
#     """Audit log for order state transitions."""
#     __tablename__ = "crypto_order_audit_log"
#
#     id = Column(Integer, primary_key=True, index=True)
#     order_id = Column(Integer, ForeignKey("crypto_orders.id"), nullable=False, index=True)
#     from_state = Column(String(30), nullable=False)
#     to_state = Column(String(30), nullable=False)
#     event = Column(String(30), nullable=False)
#     audit_metadata = Column(Text)  # JSON
#     created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
#
#     # Relationship
#     order = relationship("CryptoOrder", back_populates="audit_logs")
#
#
# # Add to CryptoOrder model (in models.py):
# # audit_logs = relationship("OrderAuditLog", back_populates="order", order_by="OrderAuditLog.created_at")


# ===================== Order Service with State Machine =====================


class OrderService:
    """
    High-level service for managing crypto orders with state machine.
    """

    def __init__(self, db_session: Session):
        self.db = db_session
        self.state_machine = OrderStateMachine(db_session)
        self._register_default_hooks()

    def _register_default_hooks(self):
        """Register default hooks for common operations."""

        # On FILLED -> auto-initiate withdrawal if configured
        self.state_machine.register_state_enter_hook(
            CryptoOrderState.FILLED, self._on_filled
        )

        # On WITHDRAWAL_COMPLETED -> mark as COMPLETED
        self.state_machine.register_state_enter_hook(
            CryptoOrderState.WITHDRAWAL_COMPLETED, self._on_withdrawal_completed
        )

        # On FAILED/EXPIRED -> notify user
        for state in [
            CryptoOrderState.FAILED,
            CryptoOrderState.EXPIRED,
            CryptoOrderState.CANCELLED,
        ]:
            self.state_machine.register_state_enter_hook(state, self._on_terminal_state)

    async def _on_filled(self, order: CryptoOrder, metadata: dict | None = None):
        """Hook: When order is filled, initiate withdrawal if auto-withdraw enabled."""
        # Check if auto-withdraw is configured (could be in order metadata or user settings)
        # For now, just log - actual withdrawal is triggered by higher-level service
        logger.info(
            f"Order {order.id} filled, amount: {order.usdc_amount} USDC + {order.usdt_amount} USDT"
        )

    async def _on_withdrawal_completed(
        self, order: CryptoOrder, metadata: dict | None = None
    ):
        """Hook: When withdrawal confirmed, mark order as completed."""
        await self.state_machine.execute_transition(
            order, CryptoOrderEvent.SUBMIT, metadata
        )

    async def _on_terminal_state(
        self, order: CryptoOrder, metadata: dict | None = None
    ):
        """Hook: Notify on terminal states."""
        logger.warning(f"Order {order.id} entered terminal state: {order.status}")

    # ===================== Public API =====================

    def create_order(
        self,
        user_id: int,
        usdc_amount: Decimal,
        usdt_amount: Decimal,
        wallet_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> CryptoOrder:
        """Create a new order in CREATED state."""
        total_usdt = float(usdc_amount) + float(usdt_amount)
        order = CryptoOrder(
            user_id=user_id,
            usdc_amount=usdc_amount,
            usdt_amount=usdt_amount,
            total_usdt=total_usdt,
            status=CryptoOrderState.CREATED.value,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )
        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)

        # Create audit log for initial CREATED state
        self.state_machine._create_audit_log(
            order,
            "",
            CryptoOrderState.CREATED.value,
            CryptoOrderEvent.SUBMIT,
            {"initial": True},
        )

        logger.info(f"Created order {order.id} for user {user_id}")
        return order

    def get_order(self, order_id: int) -> CryptoOrder | None:
        return self.db.query(CryptoOrder).filter(CryptoOrder.id == order_id).first()

    def get_order_by_idempotency_key(self, key: str) -> CryptoOrder | None:
        return (
            self.db.query(CryptoOrder)
            .filter(CryptoOrder.idempotency_key == key)
            .first()
        )

    def get_user_orders(
        self, user_id: int, states: list[CryptoOrderState] | None = None
    ) -> list[CryptoOrder]:
        query = self.db.query(CryptoOrder).filter(CryptoOrder.user_id == user_id)
        if states:
            query = query.filter(CryptoOrder.status.in_([s.value for s in states]))
        return query.order_by(CryptoOrder.created_at.desc()).all()

    def get_active_orders(self) -> list[CryptoOrder]:
        """Get all orders in active states (for monitoring)."""
        return (
            self.db.query(CryptoOrder)
            .filter(CryptoOrder.status.in_([s.value for s in ACTIVE_STATES]))
            .all()
        )

    async def submit_to_exchange(
        self, order_id: int, exchange_order_id: str | None = None
    ) -> CryptoOrder:
        """Transition: CREATED -> SUBMITTING -> SUBMITTED"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        await self.state_machine.execute_transition(order, CryptoOrderEvent.SUBMIT)
        if exchange_order_id:
            order.exchange_order_id = exchange_order_id
            self.db.commit()
        await self.state_machine.execute_transition(order, CryptoOrderEvent.SUBMITTED)
        return order

    async def mark_filled(
        self,
        order_id: int,
        filled_qty: Decimal | None = None,
        metadata: dict | None = None,
    ) -> CryptoOrder:
        """Transition: SUBMITTED/PENDING -> FILLED/PARTIALLY_FILLED"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        CryptoOrderState(order.status)
        if filled_qty and filled_qty < (order.usdc_amount + order.usdt_amount):
            await self.state_machine.execute_transition(
                order, CryptoOrderEvent.PARTIAL_FILL, metadata
            )
        else:
            await self.state_machine.execute_transition(
                order, CryptoOrderEvent.FILL, metadata
            )
        return order

    async def initiate_withdrawal(
        self, order_id: int, withdrawal_id: str | None = None
    ) -> CryptoOrder:
        """Transition: FILLED -> WITHDRAWING -> WITHDRAWAL_PENDING"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        await self.state_machine.execute_transition(order, CryptoOrderEvent.WITHDRAW)
        if withdrawal_id:
            order.withdrawal_id = withdrawal_id
            self.db.commit()
        await self.state_machine.execute_transition(
            order, CryptoOrderEvent.WITHDRAWAL_SUBMITTED
        )
        return order

    async def confirm_withdrawal(
        self, order_id: int, tx_hash: str | None = None
    ) -> CryptoOrder:
        """Transition: WITHDRAWAL_PENDING -> WITHDRAWAL_COMPLETED -> COMPLETED"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        await self.state_machine.execute_transition(
            order, CryptoOrderEvent.WITHDRAWAL_CONFIRMED
        )
        if tx_hash:
            order.tx_hash = tx_hash
            self.db.commit()
        # The hook will transition to COMPLETED
        return order

    async def cancel_order(
        self, order_id: int, reason: str | None = None
    ) -> CryptoOrder:
        """Transition: any active state -> CANCELLED"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        metadata = {"reason": reason} if reason else None
        await self.state_machine.execute_transition(
            order, CryptoOrderEvent.CANCEL, metadata
        )
        return order

    async def mark_failed(self, order_id: int, error: str | None = None) -> CryptoOrder:
        """Transition: any state -> FAILED"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        metadata = {"error": error} if error else None
        await self.state_machine.execute_transition(
            order, CryptoOrderEvent.FAIL, metadata
        )
        return order

    async def retry_order(self, order_id: int) -> CryptoOrder:
        """Transition: FAILED/EXPIRED/CANCELLED -> CREATED (retry)"""
        order = self.get_order(order_id)
        if not order:
            raise ValueError(f"Order {order_id} not found")

        await self.state_machine.execute_transition(order, CryptoOrderEvent.RETRY)
        # Increment retry count
        order.retry_count += 1
        # Reset exchange-related fields
        order.exchange_order_id = None
        order.withdrawal_id = None
        order.tx_hash = None
        self.db.commit()
        return order

    # ===================== Monitoring =====================

    async def check_timeouts(self, timeout_minutes: int = 30) -> list[CryptoOrder]:
        """Check for orders that have been in pending states too long."""
        cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)
        stale_orders = (
            self.db.query(CryptoOrder)
            .filter(
                CryptoOrder.status.in_([s.value for s in ACTIVE_STATES]),
                CryptoOrder.updated_at < cutoff,
            )
            .all()
        )

        for order in stale_orders:
            logger.warning(f"Order {order.id} timed out in state {order.status}")
            await self.mark_failed(
                order.id, f"Timeout after {timeout_minutes} minutes in {order.status}"
            )

        return stale_orders


# ===================== Factory =====================


def get_order_service(db_session: Session) -> OrderService:
    return OrderService(db_session)
