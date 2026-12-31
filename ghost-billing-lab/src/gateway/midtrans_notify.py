"""
L4 支付网关层：Midtrans 订阅扣款通知处理

真实机制：
  Midtrans 订阅的后续扣款由 Midtrans 服务端根据 schedule 自动执行，
  商户无法通过 API 手动触发单次扣款 [citation:2][citation:15]。
  扣款结果通过 HTTP Notification 推送到商户在 Dashboard 设置的
  "Recurring Notification URL" [citation:6][citation:20]。

控制点标注：
  C10 支付机构是否对代扣频率、金额分布做异常检测
      → 商户侧无法控制，但通知中的 amount 可被审计
  C11 扣款请求中的商品描述是否清晰可追溯
      → 通知中通常只包含 subscription_id 和 order_id，商品描述由商户侧
        创建订阅时的 name 决定，Midtrans 不强制向用户展示
  C12 商户被大量投诉时通道方是否暂停其代扣权限
      → 属于 Midtrans 侧风控，代码层无法观测

研究观察：
  Midtrans 的订阅通知机制意味着：一旦订阅被创建（L1），后续扣款
  完全由 Midtrans 调度，商户服务端处于"被动接收结果"的状态。
  如果商户在创建订阅时未向用户充分告知扣款周期和金额，
  用户将在没有任何商户侧交互的情况下被持续扣款。
"""
import hashlib
import json
import os
from dataclasses import dataclass
from typing import Optional

from ..agreement.models import PaymentAttempt, AttemptStatus


@dataclass
class SubscriptionNotification:
    """
    Midtrans 订阅 HTTP Notification 的解析结果。
    字段依据官方文档示例 [citation:6][citation:17]。
    """
    raw: dict
    subscription_id: str
    status_code: str
    status_message: str
    event_name: str
    transaction_id: Optional[str] = None
    order_id: Optional[str] = None
    gross_amount: Optional[str] = None
    transaction_status: Optional[str] = None
    payment_type: Optional[str] = None
    signature_key: Optional[str] = None


def parse_notification(payload: dict) -> SubscriptionNotification:
    """解析 Midtrans 订阅通知 JSON。"""
    return SubscriptionNotification(
        raw=payload,
        subscription_id=payload.get("subscription_id", ""),
        status_code=payload.get("transaction_status", payload.get("status_code", "")),
        status_message=payload.get("status_message", ""),
        event_name=payload.get("event_name", ""),
        transaction_id=payload.get("transaction_id"),
        order_id=payload.get("order_id"),
        gross_amount=payload.get("gross_amount"),
        transaction_status=payload.get("transaction_status"),
        payment_type=payload.get("payment_type"),
        signature_key=payload.get("signature_key"),
    )


def verify_signature(notif: SubscriptionNotification, server_key: str) -> bool:
    """
    Midtrans 通知签名验证。
    签名算法：SHA512(order_id + status_code + gross_amount + server_key)
    文档依据：Midtrans HTTP Notification 签名规范 [citation:6]

    注意：订阅通知的签名字段可能与普通交易通知略有差异，
    沙箱测试时应以实际收到的 payload 为准，此处提供标准交易通知的算法。
    """
    if not notif.signature_key:
        return False
    raw = (
        (notif.order_id or "")
        + (notif.status_code or "")
        + (notif.gross_amount or "")
        + server_key
    )
    expected = hashlib.sha512(raw.encode()).hexdigest()
    return expected == notif.signature_key


def apply_notification_to_attempt(
    notif: SubscriptionNotification,
    attempt: PaymentAttempt,
    server_key: Optional[str] = None,
) -> PaymentAttempt:
    """
    将通知结果写入 PaymentAttempt。
    这是 C13（扣款成功后是否向用户发送可感知确认）的上游：
    商户服务端收到通知后，才能触发用户通知。
    """
    # 签名验证（沙箱环境可选，生产必须）
    if server_key and not verify_signature(notif, server_key):
        raise ValueError("通知签名验证失败，拒绝处理")

    if notif.transaction_status in ("settlement", "capture"):
        attempt.mark_success(notif.transaction_id or notif.order_id or "UNKNOWN")
    elif notif.transaction_status in ("deny", "cancel", "expire", "failure"):
        attempt.mark_failed(
            notif.status_code,
            notif.status_message or notif.transaction_status,
        )
    else:
        # pending 等状态：保持 INITIATED，等待后续通知
        pass

    return attempt


if __name__ == "__main__":
    # 沙箱自测：解析一个示例通知 payload
    sample_payload = {
        "subscription_id": "SUB_TEST_001",
        "transaction_id": "TXN_20260101_001",
        "order_id": "sub_test_user_001_1704067200",
        "gross_amount": "99000.00",
        "transaction_status": "settlement",
        "status_message": "Success, transaction is settled",
        "payment_type": "credit_card",
        "event_name": "subscription.charge",
    }
    notif = parse_notification(sample_payload)
    print("解析结果:")
    print(f"  subscription_id: {notif.subscription_id}")
    print(f"  transaction_status: {notif.transaction_status}")
    print(f"  gross_amount: {notif.gross_amount}")

    # 模拟写入 PaymentAttempt
    attempt = PaymentAttempt(subscription_id=notif.subscription_id, amount=notif.gross_amount)
    apply_notification_to_attempt(notif, attempt)
    print(f"\nPaymentAttempt 状态: {attempt.status}, txn: {attempt.gateway_txn_id}")

    # 签名验证演示（使用假 server_key，预期失败）
    print(f"\n签名验证（假 server_key）: {verify_signature(notif, 'fake_server_key')}")
