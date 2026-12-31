"""
核心断言测试

三类断言：
  1. 协议状态机：非法状态转换必须抛异常
  2. 计费校验：金额超限、时间窗口外、状态非 ACTIVE 必须被拦截
  3. 账本：每笔事务借贷必须平衡，退款后收入归零

运行：
  cd ghost-billing-lab
  pip install pytest
  python -m pytest tests/ -v
"""

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from src.agreement.models import (
    Invoice,
    PaymentAttempt,
    Subscription,
    SubscriptionStatus,
)
from src.billing.engine import (
    BypassConfig,
    decide_charge,
    validate_amount,
    within_allowed_window,
)
from src.billing.scheduler import Scheduler
from src.ledger.ledger import AccountType, Ledger

# ---------- 1. 协议状态机 ----------


def test_activate_only_from_pending():
    sub = Subscription(user_id="u1", plan_name="p", amount="10")
    sub.activate("GW_001")
    assert sub.status == SubscriptionStatus.ACTIVE
    with pytest.raises(ValueError):
        sub.activate("GW_002")  # 已激活，不能再次激活


def test_cancel_records_timestamp_and_reason():
    sub = Subscription(user_id="u1", plan_name="p", amount="10")
    sub.activate("GW_001")
    sub.cancel("user_request")
    assert sub.status == SubscriptionStatus.CANCELLED
    assert sub.cancelled_at is not None
    assert sub.cancel_reason == "user_request"


# ---------- 2. 计费校验 ----------


def _active_sub(limit="99.00", amount="99.00") -> Subscription:
    sub = Subscription(
        user_id="u1",
        plan_name="p",
        amount=amount,
        single_amount_limit=limit,
    )
    sub.activate("GW_001")
    return sub


def test_amount_exceeds_limit_blocked():
    sub = _active_sub(limit="99.00")
    ok, msg = validate_amount(sub, "199.00")
    assert ok is False
    assert "超过签约限额" in msg


def test_amount_within_limit_passes():
    sub = _active_sub(limit="99.00")
    ok, _msg = validate_amount(sub, "99.00")
    assert ok is True


def test_non_active_subscription_blocked():
    sub = Subscription(user_id="u1", plan_name="p", amount="10")
    # 未激活，状态 PENDING
    decision = decide_charge(sub, "10.00")
    assert decision.allowed is False
    assert "协议状态" in decision.reason


def test_night_charge_blocked_by_default():
    sub = _active_sub()
    night = datetime(2026, 1, 1, 3, 0, tzinfo=timezone(timedelta(hours=8)))
    decision = decide_charge(sub, "99.00", BypassConfig(), now=night)
    assert decision.allowed is False
    assert "时间窗口" in decision.reason


def test_night_charge_passes_when_c8_bypassed():
    sub = _active_sub()
    night = datetime(2026, 1, 1, 3, 0, tzinfo=timezone(timedelta(hours=8)))
    decision = decide_charge(
        sub,
        "99.00",
        BypassConfig(bypass_time_window=True),
        now=night,
    )
    assert decision.allowed is True


def test_day_charge_within_window():
    day = datetime(2026, 1, 1, 10, 0, tzinfo=timezone(timedelta(hours=8)))
    assert within_allowed_window(day) is True


# ---------- 3. 调度器 ----------


def test_scheduler_creates_attempt_only_when_allowed():
    sub = _active_sub()
    sub.next_billing_at = time.time() - 10
    day = datetime(2026, 1, 1, 10, 0, tzinfo=timezone(timedelta(hours=8)))

    # 全开启：应创建 attempt
    r1 = Scheduler([sub], BypassConfig()).run_once(now=day.timestamp())
    assert len(r1.attempts) == 1

    # 关闭金额校验但金额超限：attempt 仍会创建（C9 被绕过）
    sub2 = _active_sub(limit="10.00", amount="99.00")
    sub2.next_billing_at = time.time() - 10
    r2 = Scheduler([sub2], BypassConfig(bypass_amount_limit=True)).run_once(
        now=day.timestamp()
    )
    assert len(r2.attempts) == 1


def test_scheduler_skips_not_due():
    sub = _active_sub()
    sub.next_billing_at = time.time() + 86400  # 明天才到期
    r = Scheduler([sub], BypassConfig()).run_once()
    assert len(r.attempts) == 0


# ---------- 4. 账本 ----------


def _paid_invoice(amount="99.00") -> Invoice:
    inv = Invoice(
        subscription_id="AGR_TEST",
        period_start=time.time() - 86400 * 30,
        period_end=time.time(),
        amount=amount,
        currency="IDR",
    )
    inv.mark_paid("ATT_TEST")
    return inv


def test_charge_transaction_balanced():
    ledger = Ledger()
    txn = ledger.record_charge(_paid_invoice())
    assert txn.is_balanced() is True
    totals = txn.totals()
    assert totals["debit"] == totals["credit"] == Decimal("99.00")


def test_refund_reverses_revenue():
    ledger = Ledger()
    inv = _paid_invoice()
    ledger.record_charge(inv)
    ledger.record_refund(inv)

    revenue = ledger.account_balance("主营业务收入", AccountType.REVENUE)
    asset = ledger.account_balance("银行存款-midtrans", AccountType.ASSET)
    assert revenue == Decimal(0)
    assert asset == Decimal(0)


def test_all_transactions_balanced_in_summary():
    ledger = Ledger()
    inv1 = _paid_invoice("99.00")
    inv2 = _paid_invoice("199.00")
    ledger.record_charge(inv1)
    ledger.record_charge(inv2)
    ledger.record_refund(inv1)

    recon = ledger.reconciliation_summary()
    assert recon["all_balanced"] is True
    assert recon["revenue_balance"] == "199.00"


# ---------- 5. 端到端一致性 ----------


def test_invoice_only_for_successful_attempt():
    from src.webhook.invoice_handler import create_invoice_for_attempt

    sub = _active_sub()
    attempt = PaymentAttempt(subscription_id=sub.agreement_no, amount=sub.amount)
    attempt.mark_failed("E001", "declined")
    with pytest.raises(ValueError):
        create_invoice_for_attempt(sub, attempt)
