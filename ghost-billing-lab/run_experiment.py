#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from src.agreement.models import Subscription
from src.billing.engine import BypassConfig
from src.billing.scheduler import Scheduler
from src.gateway.midtrans_notify import (
    apply_notification_to_attempt,
    parse_notification,
)
from src.ledger.ledger import Ledger
from src.webhook.invoice_handler import create_invoice_for_attempt, notify_user_charged

EXPERIMENT_NOW = datetime(
    2026, 1, 15, 3, 0, tzinfo=timezone(timedelta(hours=8))
).timestamp()


def build_sub(now_ts):
    sub = Subscription(
        user_id="u1", plan_name="p", amount="39.90", single_amount_limit="39.90"
    )
    sub.activate("GW1")
    sub.next_billing_at = now_ts - 10
    return sub


def run_once(cfg, now_ts):
    sub = build_sub(now_ts)
    run = Scheduler([sub], cfg).run_once(now=now_ts)
    if not run.attempts:
        return {
            "charged": False,
            "reason": run.decisions[0][1].reason,
            "invoice": False,
            "balanced": None,
        }

    attempt = run.attempts[0]
    notif = parse_notification(
        {
            "transaction_id": "T1",
            "order_id": "O1",
            "gross_amount": "39.90",
            "transaction_status": "settlement",
        }
    )
    apply_notification_to_attempt(notif, attempt)
    inv = create_invoice_for_attempt(sub, attempt)
    notify_user_charged(inv, sub.user_id)
    ledger = Ledger()
    ledger.record_charge(inv)
    return {
        "charged": True,
        "invoice": True,
        "balanced": ledger.reconciliation_summary()["all_balanced"],
    }


def main():
    print("=" * 70)
    print("幽灵扣款研究：控制点绕过对照表 (真实本地逻辑，不依赖外部沙箱)")
    print("实验基准时间: 2026-01-15 03:00:00 (凌晨)")
    print("=" * 70)
    print(
        f"{'C7关':^5}{'C8关':^5}{'C9关':^5} | {'扣款结果':^8}{'账单':^6}{'账本':^6} | 阻断原因"
    )
    print("-" * 70)

    results = []
    for c7, c8, c9 in product([False, True], repeat=3):
        cfg = BypassConfig(
            bypass_notification=c7, bypass_time_window=c8, bypass_amount_limit=c9
        )
        r = run_once(cfg, EXPERIMENT_NOW)
        r.update(C7=c7, C8=c8, C9=c9)
        results.append(r)
        print(
            f"{'是' if c7 else '否':^5}{'是' if c8 else '否':^5}{'是' if c9 else '否':^5} | "
            f"{'成功扣款' if r['charged'] else '被阻断':^8}"
            f"{'有' if r['invoice'] else '无':^6}"
            f"{'-' if r['balanced'] is None else ('是' if r['balanced'] else '否'):^6} | {r.get('reason', '')}"
        )

    print("-" * 70)
    print("结论：凌晨 3 点触发时，只有关闭 C8（时间窗口）的组合才会扣款成功。")
    print("这正是真实幽灵扣款中最常见的手法——利用夜间静默扣款，避开用户注意力。")
    Path("experiment_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    main()
