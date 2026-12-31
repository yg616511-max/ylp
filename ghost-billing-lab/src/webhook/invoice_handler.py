"""
L5 回调对账层：账单生成

职责：
  PaymentAttempt 成功 → 生成 Invoice → 触发用户可感知的扣款确认（C13）

控制点标注：
  C13 扣款成功后是否向用户发送可感知的扣款确认
      → notify_user_charged()，沙箱中记录意图，真实系统应调短信/推送/邮件
  C14 用户能否一键查看所有生效中的代扣协议
      → list_active_subscriptions()，暴露给用户端的查询入口
  C15 退款/解约请求的处理时效是否有明确承诺
      → request_refund()，记录请求时间与承诺时效

研究观察：
  幽灵扣款案例中，用户"在银行流水看到扣款，但找不到账单"。
  本模块确保沙箱中每笔成功扣款都有对应 Invoice，
  从而在对照真实案例时，能定位"账单缺失"发生在哪一环——
  是商户未生成 Invoice，还是生成了但未向用户展示。
"""
import time
import uuid
from dataclasses import dataclass
from typing import Optional

from ..agreement.models import Subscription, PaymentAttempt, Invoice, SubscriptionStatus


@dataclass
class ChargeConfirmation:
    """C13：扣款确认记录。"""
    invoice_id: str
    user_id: str
    amount: str
    channel: str          # sms / push / email
    sent_at: float
    delivered: bool = True


def notify_user_charged(
    invoice: Invoice,
    user_id: str,
    channel: str = "push",
) -> ChargeConfirmation:
    """
    C13：扣款成功后向用户发送可感知确认。
    沙箱中记录意图；真实系统应调用短信/推送/邮件服务。
    """
    return ChargeConfirmation(
        invoice_id=invoice.invoice_id,
        user_id=user_id,
        amount=invoice.amount,
        channel=channel,
        sent_at=time.time(),
        delivered=True,
    )


def create_invoice_for_attempt(
    sub: Subscription,
    attempt: PaymentAttempt,
    period_days: int = 30,
) -> Invoice:
    """
    扣款成功后生成账单。
    period_start / period_end 基于扣款时间倒推一个周期。
    """
    if attempt.status.value != "success":
        raise ValueError("只有成功的扣款才能生成账单")

    now = time.time()
    invoice = Invoice(
        subscription_id=sub.agreement_no,
        period_start=now - period_days * 86400,
        period_end=now,
        amount=attempt.amount,
        currency=attempt.currency,
        description=f"{sub.plan_name} 周期扣款",
    )
    invoice.mark_paid(attempt.attempt_id)
    return invoice


def list_active_subscriptions(subs: list[Subscription]) -> list[dict]:
    """
    C14：用户可查询的生效中协议列表。
    真实系统中此函数的结果应通过用户端页面暴露。
    """
    return [
        {
            "agreement_no": s.agreement_no,
            "plan_name": s.plan_name,
            "amount": s.amount,
            "interval": f"{s.interval} {s.interval_unit}",
            "next_billing_at": s.next_billing_at,
            "status": s.status.value,
        }
        for s in subs
        if s.status == SubscriptionStatus.ACTIVE
    ]


@dataclass
class RefundRequest:
    """C15：退款/解约请求。"""
    request_id: str
    agreement_no: str
    user_id: str
    reason: str
    requested_at: float
    promised_resolution_hours: int = 48
    resolved_at: Optional[float] = None
    resolution: Optional[str] = None


def request_refund(
    sub: Subscription,
    user_id: str,
    reason: str = "user_request",
    promised_hours: int = 48,
) -> RefundRequest:
    """C15：记录退款请求与承诺时效。"""
    return RefundRequest(
        request_id=f"REF_{uuid.uuid4().hex[:12]}",
        agreement_no=sub.agreement_no,
        user_id=user_id,
        reason=reason,
        requested_at=time.time(),
        promised_resolution_hours=promised_hours,
    )


if __name__ == "__main__":
    from ..agreement.models import Subscription, PaymentAttempt

    sub = Subscription(user_id="u_001", plan_name="会员", amount="99.00",
                       single_amount_limit="99.00", gateway="midtrans")
    sub.activate("SUB_001")
    attempt = PaymentAttempt(subscription_id=sub.agreement_no, amount=sub.amount)
    attempt.mark_success("TXN_001")

    inv = create_invoice_for_attempt(sub, attempt)
    conf = notify_user_charged(inv, sub.user_id)
    print(f"Invoice: {inv.invoice_id}, status={inv.status}, amount={inv.amount}")
    print(f"Confirmation: {conf.channel}, delivered={conf.delivered}")

    active = list_active_subscriptions([sub])
    print(f"Active subscriptions: {active}")

    ref = request_refund(sub, sub.user_id)
    print(f"Refund request: {ref.request_id}, promised={ref.promised_resolution_hours}h")
