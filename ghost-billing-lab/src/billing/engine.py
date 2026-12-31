"""
L3 计费触发层：计费引擎与扣款前校验

控制点标注：
  C7 扣款前是否向用户发送通知        → notify_before_charge()
  C8 扣款时间是否在允许窗口内        → within_allowed_window()
  C9 扣款金额是否与签约约定限额一致   → validate_amount()

设计要点：
  三个校验函数各自独立、返回布尔值，调用方 decide_charge() 汇总。
  通过 BypassConfig 可以单独关闭任意一个校验，观察链路行为。
  这正是研究"幽灵扣款"所需的实验能力：不是模拟一个假流程，
  而是在真实代码路径上标记出"哪个校验被关掉后，扣款仍然成功"。
"""
import time
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from ..agreement.models import Subscription, PaymentAttempt, SubscriptionStatus


@dataclass
class BypassConfig:
    """
    实验配置：控制哪些校验被关闭。
    默认全部开启（False 表示不绕过）。沙箱实验中逐项打开以观察效果。
    """
    bypass_notification: bool = False   # True → 关闭 C7
    bypass_time_window: bool = False    # True → 关闭 C8
    bypass_amount_limit: bool = False   # True → 关闭 C9


@dataclass
class ChargeDecision:
    allowed: bool
    reason: str
    checks: dict


def notify_before_charge(sub: Subscription, amount: str) -> bool:
    """
    C7：扣款前通知。
    真实规范（微信/支付宝周期扣款）要求扣款前向用户下发通知。
    此处返回是否已通知——沙箱环境中默认返回 True，但可被 BypassConfig 跳过。
    """
    # 真实实现应调用短信/推送/邮件服务，此处记录意图
    return True


def within_allowed_window(now=None) -> bool:
    if now is None:
        now = datetime.now(timezone(timedelta(hours=8)))
    elif isinstance(now, (int, float)):
        now = datetime.fromtimestamp(now, tz=timezone(timedelta(hours=8)))
    hour = now.hour
    return 7 <= hour < 22


def validate_amount(sub: Subscription, amount: str) -> tuple[bool, str]:
    """
    C9：金额与签约限额比对。
    若 Subscription 记录了 single_amount_limit，则扣款金额不得超过它。
    """
    try:
        amt = float(amount)
        limit = float(sub.single_amount_limit) if sub.single_amount_limit else None
    except (TypeError, ValueError):
        return False, "金额格式非法"

    if amt <= 0:
        return False, "金额必须大于 0"
    if limit is not None and amt > limit:
        return False, f"金额 {amt} 超过签约限额 {limit}"
    return True, "金额校验通过"


def decide_charge(
    sub: Subscription,
    amount: str,
    config: Optional[BypassConfig] = None,
    now: Optional[datetime] = None,
) -> ChargeDecision:
    """
    汇总三项校验，返回是否允许发起扣款。
    这是沙箱实验的核心观察点：修改 config 中的 bypass_* 字段，
    观察 allowed 是否从 False 变为 True。
    """
    config = config or BypassConfig()
    checks = {}

    # 前置：协议必须处于 ACTIVE
    if sub.status != SubscriptionStatus.ACTIVE:
        return ChargeDecision(False, f"协议状态 {sub.status} 不可扣款", {"status": False})

    # C9 金额校验
    if config.bypass_amount_limit:
        checks["C9_amount"] = "BYPASSED"
    else:
        ok, msg = validate_amount(sub, amount)
        checks["C9_amount"] = ok
        if not ok:
            return ChargeDecision(False, msg, checks)

    # C8 时间窗口
    if config.bypass_time_window:
        checks["C8_time_window"] = "BYPASSED"
    else:
        ok = within_allowed_window(now)
        checks["C8_time_window"] = ok
        if not ok:
            return ChargeDecision(False, "不在允许扣款时间窗口（7:00–22:00）", checks)

    # C7 扣款前通知
    if config.bypass_notification:
        checks["C7_notification"] = "BYPASSED"
    else:
        ok = notify_before_charge(sub, amount)
        checks["C7_notification"] = ok
        if not ok:
            return ChargeDecision(False, "扣款前通知未送达", checks)

    return ChargeDecision(True, "所有校验通过，允许扣款", checks)


if __name__ == "__main__":
    from ..agreement.models import Subscription

    sub = Subscription(
        user_id="u_001", plan_name="会员", amount="99.00",
        single_amount_limit="99.00", gateway="midtrans",
    )
    sub.activate("SUB_TEST_001")

    # 实验 1：全部校验开启，凌晨 3 点扣款
    night = datetime(2026, 1, 1, 3, 0, tzinfo=timezone(timedelta(hours=8)))
    d1 = decide_charge(sub, "99.00", BypassConfig(), now=night)
    print("实验1 全开启+凌晨:", d1.allowed, d1.reason, d1.checks)

    # 实验 2：关闭时间窗口校验，凌晨扣款
    d2 = decide_charge(sub, "99.00", BypassConfig(bypass_time_window=True), now=night)
    print("实验2 关C8+凌晨:", d2.allowed, d2.reason, d2.checks)

    # 实验 3：关闭金额校验，超额扣款
    d3 = decide_charge(sub, "9999.00", BypassConfig(bypass_amount_limit=True))
    print("实验3 关C9+超额:", d3.allowed, d3.reason, d3.checks)
