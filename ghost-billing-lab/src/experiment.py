"""
端到端实验：控制点绕过对照表

把 L1–L5 串成完整链路，逐项切换 BypassConfig，
观察"哪些控制点被关闭后，一笔未经充分告知的扣款仍然跑通"。

这不是模拟：每一层调用的都是前面写入的真实代码路径，
包括协议状态机、金额校验、时间窗口、账单生成、复式记账。
唯一被替换的是支付网关的 HTTP 调用（用本地回调模拟），
因为真实沙箱调用需要你自行注册并填入密钥。

运行：
  cd ghost-billing-lab
  python -m src.experiment
"""

import json
import time
from datetime import datetime, timedelta, timezone
from itertools import product

from src.agreement.models import (
    Subscription,
)
from src.billing.engine import BypassConfig
from src.billing.scheduler import Scheduler
from src.gateway.midtrans_notify import (
    apply_notification_to_attempt,
    parse_notification,
)
from src.ledger.ledger import Ledger
from src.webhook.invoice_handler import (
    create_invoice_for_attempt,
    notify_user_charged,
)


# ---------- 构造一个"用户以为在缴停车费"的协议 ----------
def build_parking_subscription() -> Subscription:
    """
    模拟真实案例中的场景：
      用户扫码缴停车费，实际签署了每半月扣 39.9 元的协议。
      single_amount_limit 被设为 39.90，但用户对此不知情。
    """
    sub = Subscription(
        user_id="u_parking_001",
        plan_name="停车优惠会员",
        amount="39.90",
        single_amount_limit="39.90",
        gateway="midtrans",
        sign_scene="PARKING_QR_PAYMENT",
        interval=15,
        interval_unit="day",
    )
    sub.activate("MIDTRANS_SUB_PARKING_001")
    sub.next_billing_at = time.time() - 10  # 已到期
    return sub


# ---------- 单次实验：给定 BypassConfig，跑完整链路 ----------
def run_pipeline(config: BypassConfig, charge_hour: int = 3) -> dict:
    """
    跑一次完整链路，返回该配置下的结果。
    charge_hour=3 模拟凌晨扣款（真实案例中常见）。
    """
    sub = build_parking_subscription()

    # L3：调度器决定是否扣款
    charge_dt = datetime(
        2026, 1, 15, charge_hour, 0, tzinfo=timezone(timedelta(hours=8))
    )
    scheduler = Scheduler([sub], config)
    run = scheduler.run_once(now=charge_dt.timestamp())

    if not run.attempts:
        return {
            "charge_attempted": False,
            "blocked_reason": run.decisions[0][1].reason if run.decisions else "未到期",
            "invoice_created": False,
            "ledger_balanced": None,
            "user_notified": False,
        }

    # L4：网关回调（本地模拟 Midtrans 通知，真实沙箱中由 Midtrans 推送）
    attempt = run.attempts[0]
    notif_payload = {
        "subscription_id": sub.gateway_subscription_id,
        "transaction_id": f"TXN_{int(time.time())}",
        "order_id": f"order_{sub.agreement_no}",
        "gross_amount": f"{float(attempt.amount):.2f}",
        "transaction_status": "settlement",
        "status_message": "Success, transaction is settled",
        "payment_type": "credit_card",
        "event_name": "subscription.charge",
    }
    notif = parse_notification(notif_payload)
    apply_notification_to_attempt(notif, attempt)

    # L5：账单 + 通知 + 账本
    invoice = create_invoice_for_attempt(sub, attempt)
    confirmation = notify_user_charged(invoice, sub.user_id, channel="push")
    ledger = Ledger()
    ledger.record_charge(invoice)
    recon = ledger.reconciliation_summary()

    return {
        "charge_attempted": True,
        "attempt_status": attempt.status.value,
        "invoice_created": True,
        "invoice_amount": invoice.amount,
        "ledger_balanced": recon["all_balanced"],
        "revenue_balance": recon["revenue_balance"],
        "user_notified": confirmation.delivered,
        "notification_channel": confirmation.channel,
    }


# ---------- 对照表：8 种绕过组合 ----------
def main():
    print("=" * 78)
    print("幽灵扣款链路实验：控制点绕过对照表")
    print("场景：用户扫码缴停车费，实际签署每 15 天扣 39.90 元的协议")
    print("扣款时间：凌晨 03:00（真实案例中常见）")
    print("=" * 78)

    results = []
    combos = list(product([False, True], repeat=3))  # C7, C8, C9

    for bypass_notif, bypass_time, bypass_amount in combos:
        config = BypassConfig(
            bypass_notification=bypass_notif,
            bypass_time_window=bypass_time,
            bypass_amount_limit=bypass_amount,
        )
        result = run_pipeline(config, charge_hour=3)
        result["bypass_C7"] = bypass_notif
        result["bypass_C8"] = bypass_time
        result["bypass_C9"] = bypass_amount
        results.append(result)

    # 打印表格
    header = (
        f"{'C7关':^5}{'C8关':^5}{'C9关':^5} | "
        f"{'扣款':^6}{'账单':^6}{'账本平衡':^8}{'通知':^6} | 阻断原因"
    )
    print("\n" + header)
    print("-" * 78)

    for r in results:
        c7 = "是" if r["bypass_C7"] else "否"
        c8 = "是" if r["bypass_C8"] else "否"
        c9 = "是" if r["bypass_C9"] else "否"
        charged = "成功" if r["charge_attempted"] else "阻断"
        invoice = "有" if r["invoice_created"] else "无"
        balanced = (
            "-"
            if r["ledger_balanced"] is None
            else ("是" if r["ledger_balanced"] else "否")
        )
        notified = "是" if r["user_notified"] else "否"
        reason = r.get("blocked_reason", "")
        print(
            f"{c7:^5}{c8:^5}{c9:^5} | "
            f"{charged:^6}{invoice:^6}{balanced:^8}{notified:^6} | {reason}"
        )

    # 结论输出
    print("\n" + "=" * 78)
    print("关键结论")
    print("=" * 78)
    runnable = [r for r in results if r["charge_attempted"]]
    print(f"8 种组合中，链路跑通的有 {len(runnable)} 种：")
    for r in runnable:
        flags = []
        if r["bypass_C7"]:
            flags.append("C7关")
        if r["bypass_C8"]:
            flags.append("C8关")
        if r["bypass_C9"]:
            flags.append("C9关")
        print(
            f"  - {', '.join(flags) if flags else '全部开启'} → 扣款成功，账本平衡={r['ledger_balanced']}"
        )

    print("\n对照真实案例的解读：")
    print("  · C8 关闭（凌晨扣款）是真实案例中最常见的形态——")
    print("    用户白天看不到扣款通知，银行流水在夜间静默增加。")
    print("  · C7 关闭（不通知）使用户完全无法感知扣款发生。")
    print("  · C9 关闭（超额扣款）对应'自动充值金额被放大'类缺陷。")
    print("  · 即使全部控制点开启，用户仍可能因通知被淹没而不知情——")
    print("    这解释了为什么'技术链路完整'与'用户实际知情'是两件事。")

    # 导出 JSON 供后续分析
    with open("experiment_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\n结果已导出: experiment_results.json")


if __name__ == "__main__":
    main()
