"""
L2 协议存储层：数据模型

三张核心表：
  Subscription    - 代扣协议。对应支付宝 external_agreement_no / Midtrans subscription_id
  PaymentAttempt  - 每次扣款尝试。一次协议对应多次尝试，记录成功/失败与网关流水号
  Invoice         - 账单。扣款成功后生成，用于对账与用户可查询的消费凭证

控制点标注：
  C4 协议号是否与用户身份、签约场景、扣款限额绑定
     → Subscription 表必须包含 user_id、sign_scene、single_amount_limit 三列
  C5 协议状态是否可被用户独立查询
     → status 列 + query_by_user() 方法，但"用户能否查到"取决于是否暴露查询入口
  C6 解约入口是否在用户可感知的位置
     → cancelled_at / cancel_reason 列，记录解约行为本身

研究观察：
  真实幽灵扣款案例中，用户往往能在银行流水里看到扣款，
  却在商户侧或支付平台侧找不到对应的"协议"记录。
  这个数据模型的作用是：在沙箱中完整记录每一笔协议与扣款的关联，
  从而对照真实案例中"记录缺失"发生在哪一层。
"""
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SubscriptionStatus(str, Enum):
    PENDING = "pending"        # 已创建，等待用户确认签约
    ACTIVE = "active"          # 签约成功，可发起扣款
    PAUSED = "paused"          # 暂停，不扣款但协议保留
    CANCELLED = "cancelled"    # 用户或商户解约
    EXPIRED = "expired"        # 达到 max_interval 或有效期结束


class AttemptStatus(str, Enum):
    INITIATED = "initiated"    # 已发起，等待网关返回
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"      # 失败后进入重试队列


class InvoiceStatus(str, Enum):
    ISSUED = "issued"          # 已开具，待支付
    PAID = "paid"              # 已支付
    REFUNDED = "refunded"
    VOID = "void"


@dataclass
class Subscription:
    """
    代扣协议记录。
    agreement_no 是商户侧唯一标识，gateway_subscription_id 是支付机构返回的 ID。
    两者必须同时存在，才能在真实扣款时正确关联。
    """
    user_id: str
    plan_name: str
    amount: str                      # 单次扣款金额，字符串避免浮点误差
    currency: str = "IDR"
    interval: int = 1
    interval_unit: str = "month"     # day / week / month
    max_interval: Optional[int] = 12

    # C4：签约场景与限额必须显式记录，否则无法追溯"用户在哪签的、签了多少"
    sign_scene: Optional[str] = None
    single_amount_limit: Optional[str] = None  # 签约时约定的单次上限

    # 协议标识
    agreement_no: str = field(default_factory=lambda: f"AGR_{uuid.uuid4().hex[:12]}")
    gateway: str = ""                # alipay / midtrans / huawei
    gateway_subscription_id: Optional[str] = None  # 支付机构返回的 ID

    # 状态与时间
    status: SubscriptionStatus = SubscriptionStatus.PENDING
    created_at: float = field(default_factory=time.time)
    activated_at: Optional[float] = None
    next_billing_at: Optional[float] = None
    cancelled_at: Optional[float] = None
    cancel_reason: Optional[str] = None

    def activate(self, gateway_subscription_id: str) -> None:
        """签约回调验签通过后调用。C3 的实现位置。"""
        if self.status != SubscriptionStatus.PENDING:
            raise ValueError(f"状态 {self.status} 不允许激活")
        self.gateway_subscription_id = gateway_subscription_id
        self.status = SubscriptionStatus.ACTIVE
        self.activated_at = time.time()

    def cancel(self, reason: str = "user_request") -> None:
        """C6：解约行为本身必须被记录，否则用户说"我取消了"时无据可查。"""
        self.status = SubscriptionStatus.CANCELLED
        self.cancelled_at = time.time()
        self.cancel_reason = reason


@dataclass
class PaymentAttempt:
    """
    一次扣款尝试。
    关键字段 gateway_txn_id 是支付机构返回的流水号，用于对账。
    """
    subscription_id: str             # 关联 Subscription.agreement_no
    amount: str
    currency: str = "IDR"

    attempt_id: str = field(default_factory=lambda: f"ATT_{uuid.uuid4().hex[:12]}")
    status: AttemptStatus = AttemptStatus.INITIATED
    gateway_txn_id: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None

    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    retry_count: int = 0

    def mark_success(self, gateway_txn_id: str) -> None:
        self.status = AttemptStatus.SUCCESS
        self.gateway_txn_id = gateway_txn_id
        self.completed_at = time.time()

    def mark_failed(self, code: str, message: str) -> None:
        self.status = AttemptStatus.FAILED
        self.error_code = code
        self.error_message = message
        self.completed_at = time.time()


@dataclass
class Invoice:
    """
    账单。扣款成功后生成，是用户可查询的消费凭证。
    幽灵扣款案例中，用户往往"在银行流水看到扣款，但找不到对应账单"——
    这个表的存在是为了在沙箱中确保每笔扣款都有对应账单，
    从而定位真实案例中"账单缺失"发生在哪一环。
    """
    subscription_id: str
    period_start: float
    period_end: float
    amount: str
    currency: str = "IDR"

    invoice_id: str = field(default_factory=lambda: f"INV_{uuid.uuid4().hex[:12]}")
    status: InvoiceStatus = InvoiceStatus.ISSUED
    payment_attempt_id: Optional[str] = None
    issued_at: float = field(default_factory=time.time)
    paid_at: Optional[float] = None
    description: str = ""

    def mark_paid(self, attempt_id: str) -> None:
        self.status = InvoiceStatus.PAID
        self.payment_attempt_id = attempt_id
        self.paid_at = time.time()


if __name__ == "__main__":
    # 自测：构造一条完整链路的数据记录
    sub = Subscription(
        user_id="u_001",
        plan_name="会员服务",
        amount="99000",
        gateway="midtrans",
        sign_scene="PARKING_PAYMENT",
        single_amount_limit="99000",
    )
    sub.activate("MIDTRANS_SUB_001")

    attempt = PaymentAttempt(subscription_id=sub.agreement_no, amount=sub.amount)
    attempt.mark_success("TXN_20260101_001")

    invoice = Invoice(
        subscription_id=sub.agreement_no,
        period_start=time.time() - 86400 * 30,
        period_end=time.time(),
        amount=sub.amount,
        description="2026-01 会员服务",
    )
    invoice.mark_paid(attempt.attempt_id)

    print("Subscription:", sub.agreement_no, sub.status)
    print("Attempt:", attempt.attempt_id, attempt.status, attempt.gateway_txn_id)
    print("Invoice:", invoice.invoice_id, invoice.status)
    print("\n三表关联：subscription.agreement_no → attempt.subscription_id → invoice.subscription_id")
