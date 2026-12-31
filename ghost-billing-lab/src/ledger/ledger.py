"""
L5 回调对账层：复式记账账本

职责：
  每笔扣款成功后生成借贷分录，确保账实相符。
  这是"幽灵扣款在账本层是干净的"这一判断的代码验证：
  商户确实记了收入，用户确实少了钱，账本本身没有漏洞，
  漏洞在授权环节（L1-L3）。

设计参照：
  Recurso 的账本一致性设计——发票开具、支付结算、收入确认
  分别产生可追溯的 journal entries 。

分录规则（简化）：
  扣款成功：
    借：银行存款（资产增加）
    贷：主营业务收入（收入增加）
  退款：
    借：主营业务收入（收入减少）
    贷：银行存款（资产减少）
"""

import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from ..agreement.models import Invoice


class AccountType(str, Enum):
    ASSET = "asset"  # 银行存款
    LIABILITY = "liability"
    REVENUE = "revenue"  # 主营业务收入
    EXPENSE = "expense"


class Direction(str, Enum):
    DEBIT = "debit"  # 借
    CREDIT = "credit"  # 贷


@dataclass
class JournalEntry:
    """一条分录：单个账户的单方向变动。"""

    entry_id: str
    transaction_id: str  # 关联的账本事务
    account: str
    account_type: AccountType
    direction: Direction
    amount: Decimal
    currency: str
    created_at: float = field(default_factory=time.time)
    description: str = ""


@dataclass
class LedgerTransaction:
    """
    一笔账本事务，包含至少两条分录（一借一贷）。
    借贷必须平衡，这是复式记账的硬约束。
    """

    transaction_id: str
    entries: list[JournalEntry] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    reference: str = ""  # 关联 invoice_id 或 attempt_id

    def add_entry(
        self,
        account: str,
        account_type: AccountType,
        direction: Direction,
        amount: Decimal,
        currency: str,
        description: str = "",
    ) -> JournalEntry:
        entry = JournalEntry(
            entry_id=f"JE_{uuid.uuid4().hex[:10]}",
            transaction_id=self.transaction_id,
            account=account,
            account_type=account_type,
            direction=direction,
            amount=amount,
            currency=currency,
            description=description,
        )
        self.entries.append(entry)
        return entry

    def is_balanced(self) -> bool:
        """借贷总额必须相等。"""
        debits = sum(e.amount for e in self.entries if e.direction == Direction.DEBIT)
        credits = sum(e.amount for e in self.entries if e.direction == Direction.CREDIT)
        return debits == credits

    def totals(self) -> dict:
        return {
            "debit": sum(
                e.amount for e in self.entries if e.direction == Direction.DEBIT
            ),
            "credit": sum(
                e.amount for e in self.entries if e.direction == Direction.CREDIT
            ),
            "balanced": self.is_balanced(),
        }


class Ledger:
    """账本：记录所有事务，提供余额与对账查询。"""

    def __init__(self):
        self.transactions: list[LedgerTransaction] = []

    def record_charge(
        self, invoice: Invoice, gateway: str = "midtrans"
    ) -> LedgerTransaction:
        """
        扣款成功 → 生成分录：
          借：银行存款（资产增加）
          贷：主营业务收入（收入增加）
        """
        txn = LedgerTransaction(
            transaction_id=f"TXN_LDG_{uuid.uuid4().hex[:10]}",
            reference=invoice.invoice_id,
        )
        amount = Decimal(invoice.amount)
        currency = invoice.currency

        txn.add_entry(
            account=f"银行存款-{gateway}",
            account_type=AccountType.ASSET,
            direction=Direction.DEBIT,
            amount=amount,
            currency=currency,
            description=f"收到扣款 {invoice.invoice_id}",
        )
        txn.add_entry(
            account="主营业务收入",
            account_type=AccountType.REVENUE,
            direction=Direction.CREDIT,
            amount=amount,
            currency=currency,
            description=f"确认收入 {invoice.invoice_id}",
        )

        if not txn.is_balanced():
            raise RuntimeError("账本事务不平衡，拒绝记录")

        self.transactions.append(txn)
        return txn

    def record_refund(
        self, invoice: Invoice, gateway: str = "midtrans"
    ) -> LedgerTransaction:
        """退款 → 反向分录。"""
        txn = LedgerTransaction(
            transaction_id=f"TXN_REF_{uuid.uuid4().hex[:10]}",
            reference=f"REFUND_{invoice.invoice_id}",
        )
        amount = Decimal(invoice.amount)
        currency = invoice.currency

        txn.add_entry(
            account="主营业务收入",
            account_type=AccountType.REVENUE,
            direction=Direction.DEBIT,
            amount=amount,
            currency=currency,
            description=f"退款冲减收入 {invoice.invoice_id}",
        )
        txn.add_entry(
            account=f"银行存款-{gateway}",
            account_type=AccountType.ASSET,
            direction=Direction.CREDIT,
            amount=amount,
            currency=currency,
            description=f"退回款项 {invoice.invoice_id}",
        )

        if not txn.is_balanced():
            raise RuntimeError("账本事务不平衡，拒绝记录")

        self.transactions.append(txn)
        return txn

    def account_balance(self, account: str, account_type: AccountType) -> Decimal:
        """
        账户余额。
        资产类：借增贷减；收入类：贷增借减。
        """
        balance = Decimal(0)
        for txn in self.transactions:
            for e in txn.entries:
                if e.account != account or e.account_type != account_type:
                    continue
                if account_type == AccountType.ASSET:
                    balance += e.amount if e.direction == Direction.DEBIT else -e.amount
                else:
                    balance += (
                        e.amount if e.direction == Direction.CREDIT else -e.amount
                    )
        return balance

    def reconciliation_summary(self) -> dict:
        """对账汇总：所有事务是否平衡、收入总额、资产总额。"""
        return {
            "total_transactions": len(self.transactions),
            "all_balanced": all(t.is_balanced() for t in self.transactions),
            "revenue_balance": str(
                self.account_balance("主营业务收入", AccountType.REVENUE)
            ),
            "asset_balance": str(
                self.account_balance("银行存款-midtrans", AccountType.ASSET)
            ),
        }


if __name__ == "__main__":
    from ..agreement.models import Invoice, PaymentAttempt, Subscription

    sub = Subscription(
        user_id="u_001",
        plan_name="会员",
        amount="99.00",
        single_amount_limit="99.00",
        gateway="midtrans",
    )
    sub.activate("SUB_001")
    attempt = PaymentAttempt(subscription_id=sub.agreement_no, amount=sub.amount)
    attempt.mark_success("TXN_001")

    inv = Invoice(
        subscription_id=sub.agreement_no,
        period_start=time.time() - 86400 * 30,
        period_end=time.time(),
        amount=sub.amount,
        description="会员周期扣款",
    )
    inv.mark_paid(attempt.attempt_id)

    ledger = Ledger()
    txn = ledger.record_charge(inv)
    print("扣款分录:")
    for e in txn.entries:
        print(f"  {e.direction.value} {e.account} {e.amount} {e.currency}")
    print(f"平衡: {txn.is_balanced()}")

    refund_txn = ledger.record_refund(inv)
    print("\n退款分录:")
    for e in refund_txn.entries:
        print(f"  {e.direction.value} {e.account} {e.amount} {e.currency}")
    print(f"平衡: {refund_txn.is_balanced()}")

    print("\n对账汇总:", ledger.reconciliation_summary())
