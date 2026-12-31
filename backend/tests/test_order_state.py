"""
Order State Machine Tests
Tests for the actual implementation in app.core.order_state
"""

from decimal import Decimal

import pytest
from app.core.models import CryptoOrderAuditLog
from app.core.order_state import (
    VALID_TRANSITIONS,
    CryptoOrderEvent,
    CryptoOrderState,
    OrderStateMachine,
    StateTransitionError,
    get_order_service,
)
from app.core.utils.crypto import generate_idempotency_key
from sqlalchemy.orm import Session


class TestCryptoOrderState:
    """Test CryptoOrderState enum."""

    def test_all_states_defined(self):
        """Test all expected states are defined."""
        expected_states = {
            "created",
            "submitting",
            "submitted",
            "pending",
            "partially_filled",
            "filled",
            "withdrawing",
            "withdrawal_pending",
            "withdrawal_completed",
            "completed",
            "cancelled",
            "failed",
            "expired",
        }
        actual_states = {s.value for s in CryptoOrderState}
        assert actual_states == expected_states

    def test_state_values_lowercase(self):
        """Test all state values are lowercase."""
        for state in CryptoOrderState:
            assert state.value == state.value.lower()


class TestCryptoOrderEvent:
    """Test CryptoOrderEvent enum."""

    def test_all_events_defined(self):
        """Test all expected events are defined."""
        expected_events = {
            "submit",
            "submitted",
            "fill",
            "partial_fill",
            "withdraw",
            "withdrawal_submitted",
            "withdrawal_confirmed",
            "cancel",
            "fail",
            "timeout",
            "retry",
        }
        actual_events = {e.value for e in CryptoOrderEvent}
        assert actual_events == expected_events


class TestValidTransitions:
    """Test VALID_TRANSITIONS mapping."""

    def test_created_has_valid_transitions(self):
        """Test CREATED state has valid transitions."""
        transitions = [
            e for (s, e) in VALID_TRANSITIONS if s == CryptoOrderState.CREATED
        ]
        assert CryptoOrderEvent.SUBMIT in transitions
        assert CryptoOrderEvent.CANCEL in transitions

    def test_submitted_has_valid_transitions(self):
        """Test SUBMITTED state has valid transitions."""
        transitions = [
            e for (s, e) in VALID_TRANSITIONS if s == CryptoOrderState.SUBMITTED
        ]
        assert CryptoOrderEvent.FILL in transitions
        assert CryptoOrderEvent.PARTIAL_FILL in transitions
        assert CryptoOrderEvent.CANCEL in transitions
        assert CryptoOrderEvent.TIMEOUT in transitions

    def test_terminal_states_have_no_outgoing_except_retry(self):
        """Test terminal states have no outgoing transitions except RETRY."""
        terminal_states = {
            CryptoOrderState.COMPLETED,
            CryptoOrderState.CANCELLED,
            CryptoOrderState.FAILED,
            CryptoOrderState.EXPIRED,
        }
        for terminal in terminal_states:
            transitions = [e for (s, e) in VALID_TRANSITIONS if s == terminal]
            # COMPLETED should have no outgoing transitions
            if terminal == CryptoOrderState.COMPLETED:
                assert len(transitions) == 0
            else:
                # FAILED, CANCELLED, EXPIRED should only have RETRY
                assert len(transitions) == 1
                assert transitions[0] == CryptoOrderEvent.RETRY

    def test_retry_from_failed_states(self):
        """Test retry transitions from failed/expired/cancelled states."""
        for state in [
            CryptoOrderState.FAILED,
            CryptoOrderState.EXPIRED,
            CryptoOrderState.CANCELLED,
        ]:
            transitions = [e for (s, e) in VALID_TRANSITIONS if s == state]
            assert CryptoOrderEvent.RETRY in transitions
            next_state = VALID_TRANSITIONS[(state, CryptoOrderEvent.RETRY)]
            assert next_state == CryptoOrderState.CREATED


class TestOrderStateMachine:
    """Test OrderStateMachine class."""

    def test_initialization(self, db_session: Session):
        """Test OrderStateMachine initializes correctly."""
        machine = OrderStateMachine(db_session)
        assert machine.db == db_session
        assert machine._transition_hooks == {}
        assert machine._state_enter_hooks == {}
        assert machine._state_exit_hooks == {}

    def test_get_valid_transitions(self, db_session: Session):
        """Test getting valid transitions for a state."""
        machine = OrderStateMachine(db_session)
        transitions = machine.get_valid_transitions(CryptoOrderState.CREATED)
        assert CryptoOrderEvent.SUBMIT in transitions
        assert CryptoOrderEvent.CANCEL in transitions

    def test_can_transition(self, db_session: Session):
        """Test checking if transition is valid."""
        machine = OrderStateMachine(db_session)
        assert (
            machine.can_transition(CryptoOrderState.CREATED, CryptoOrderEvent.SUBMIT)
            is True
        )
        assert (
            machine.can_transition(CryptoOrderState.CREATED, CryptoOrderEvent.FILL)
            is False
        )

    def test_transition_returns_new_state(self, db_session: Session):
        """Test transition returns the new state."""
        machine = OrderStateMachine(db_session)
        new_state = machine.transition(
            CryptoOrderState.CREATED, CryptoOrderEvent.SUBMIT
        )
        assert new_state == CryptoOrderState.SUBMITTING

    def test_invalid_transition_raises_error(self, db_session: Session):
        """Test invalid transition raises StateTransitionError."""
        machine = OrderStateMachine(db_session)
        with pytest.raises(StateTransitionError):
            machine.transition(CryptoOrderState.CREATED, CryptoOrderEvent.FILL)

    def test_register_hooks(self, db_session: Session):
        """Test registering hooks."""
        machine = OrderStateMachine(db_session)
        called = []

        def hook(order, metadata=None):
            called.append(True)

        machine.register_transition_hook(CryptoOrderEvent.SUBMIT, hook)
        machine.register_state_enter_hook(CryptoOrderState.SUBMITTING, hook)
        machine.register_state_exit_hook(CryptoOrderState.CREATED, hook)

        assert CryptoOrderEvent.SUBMIT in machine._transition_hooks
        assert CryptoOrderState.SUBMITTING in machine._state_enter_hooks
        assert CryptoOrderState.CREATED in machine._state_exit_hooks


class TestOrderService:
    """Test OrderService class."""

    def test_create_order(self, db_session: Session):
        """Test creating a new order."""
        service = get_order_service(db_session)
        idem_key = generate_idempotency_key()

        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(50),
            usdt_amount=Decimal(50),
            idempotency_key=idem_key,
        )

        assert order.id is not None
        assert order.user_id == 1
        assert order.usdc_amount == Decimal(50)
        assert order.usdt_amount == Decimal(50)
        assert order.total_usdt == 100.0
        assert order.status == CryptoOrderState.CREATED.value
        assert order.idempotency_key == idem_key

    def test_create_order_duplicate_idem(self, db_session: Session):
        """Test creating order with duplicate idempotency key raises error."""
        service = get_order_service(db_session)
        idem_key = "duplicate_test_key"

        service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key=idem_key,
        )

        with pytest.raises(Exception) as exc_info:
            service.create_order(
                user_id=1,
                usdc_amount=Decimal(200),
                usdt_amount=Decimal(0),
                idempotency_key=idem_key,
            )
        assert "already exists" in str(exc_info.value) or "UNIQUE constraint" in str(
            exc_info.value
        )

    def test_get_order(self, db_session: Session):
        """Test getting order by ID."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="test_get_123",
        )

        retrieved = service.get_order(order.id)
        assert retrieved is not None
        assert retrieved.id == order.id

    def test_get_order_by_idempotency_key(self, db_session: Session):
        """Test getting order by idempotency key."""
        service = get_order_service(db_session)
        idem_key = "test_idem_get_456"
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key=idem_key,
        )

        retrieved = service.get_order_by_idempotency_key(idem_key)
        assert retrieved is not None
        assert retrieved.id == order.id

    def test_get_user_orders(self, db_session: Session):
        """Test getting orders for a user."""
        service = get_order_service(db_session)

        service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="user_1_a",
        )
        service.create_order(
            user_id=1,
            usdc_amount=Decimal(200),
            usdt_amount=Decimal(0),
            idempotency_key="user_1_b",
        )
        service.create_order(
            user_id=2,
            usdc_amount=Decimal(300),
            usdt_amount=Decimal(0),
            idempotency_key="user_2_a",
        )

        user1_orders = service.get_user_orders(1)
        assert len(user1_orders) == 2
        assert all(o.user_id == 1 for o in user1_orders)

        user2_orders = service.get_user_orders(2)
        assert len(user2_orders) == 1

    @pytest.mark.asyncio
    async def test_submit_to_exchange(self, db_session: Session):
        """Test submitting order to exchange."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="submit_test",
        )

        updated = await service.submit_to_exchange(order.id, "exchange_123")
        assert updated.status == CryptoOrderState.SUBMITTED.value
        assert updated.exchange_order_id == "exchange_123"

    @pytest.mark.asyncio
    async def test_mark_filled(self, db_session: Session):
        """Test marking order as filled."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="fill_test",
        )

        # Submit first
        await service.submit_to_exchange(order.id, "exch_123")

        # Mark filled
        updated = await service.mark_filled(order.id)
        assert updated.status == CryptoOrderState.FILLED.value

    @pytest.mark.asyncio
    async def test_cancel_order(self, db_session: Session):
        """Test cancelling an order."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="cancel_test",
        )

        updated = await service.cancel_order(order.id, "User requested")
        assert updated.status == CryptoOrderState.CANCELLED.value

    @pytest.mark.asyncio
    async def test_cancel_non_cancellable(self, db_session: Session):
        """Test cancelling a filled order fails."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="cancel_filled_test",
        )

        await service.submit_to_exchange(order.id, "exch_123")
        await service.mark_filled(order.id)

        with pytest.raises(StateTransitionError):
            await service.cancel_order(order.id)

    @pytest.mark.asyncio
    async def test_retry_order(self, db_session: Session):
        """Test retrying a failed order."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="retry_test",
        )

        # Submit to exchange first (needed before marking failed)
        await service.submit_to_exchange(order.id, "exch_retry")

        await service.mark_failed(order.id, "Test error")
        assert order.status == CryptoOrderState.FAILED.value

        updated = await service.retry_order(order.id)
        assert updated.status == CryptoOrderState.CREATED.value
        assert updated.retry_count == 1

    @pytest.mark.asyncio
    async def test_get_order_audit_log(self, db_session: Session):
        """Test audit log is created."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="audit_test",
        )

        # Check audit log was created
        audit_logs = (
            db_session.query(CryptoOrderAuditLog)
            .filter(CryptoOrderAuditLog.order_id == order.id)
            .all()
        )
        assert len(audit_logs) >= 1
        assert audit_logs[0].to_state == "created"


class TestOrderStateMachineIntegration:
    """Integration tests for state machine flow."""

    @pytest.mark.asyncio
    async def test_complete_buy_flow(self, db_session: Session):
        """Test complete buy flow: created -> submitted -> filled -> withdrawal -> completed."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="complete_flow",
        )

        assert order.status == CryptoOrderState.CREATED.value

        # Submit to exchange
        order = await service.submit_to_exchange(order.id, "binance_123")
        assert order.status == CryptoOrderState.SUBMITTED.value

        # Fill
        order = await service.mark_filled(order.id)
        assert order.status == CryptoOrderState.FILLED.value

        # Initiate withdrawal
        order = await service.initiate_withdrawal(order.id, "withdraw_123")
        assert order.status == CryptoOrderState.WITHDRAWAL_PENDING.value

        # Confirm withdrawal
        order = await service.confirm_withdrawal(order.id, "tx_hash_123")
        assert order.status == CryptoOrderState.COMPLETED.value

    @pytest.mark.asyncio
    async def test_partial_fill_flow(self, db_session: Session):
        """Test partial fill then complete fill."""
        service = get_order_service(db_session)
        order = service.create_order(
            user_id=1,
            usdc_amount=Decimal(100),
            usdt_amount=Decimal(0),
            idempotency_key="partial_flow",
        )

        await service.submit_to_exchange(order.id, "exch_456")

        # Partial fill
        order = await service.mark_filled(order.id, filled_qty=Decimal(50))
        assert order.status == CryptoOrderState.PARTIALLY_FILLED.value

        # Complete fill
        order = await service.mark_filled(order.id, filled_qty=Decimal(100))
        assert order.status == CryptoOrderState.FILLED.value
