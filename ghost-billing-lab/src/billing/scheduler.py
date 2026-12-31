import time
from dataclasses import dataclass, field

from ..agreement.models import PaymentAttempt, SubscriptionStatus
from .engine import BypassConfig, ChargeDecision, decide_charge


@dataclass
class SchedulerRun:
    started_at: float = field(default_factory=time.time)
    scanned: int = 0
    due: int = 0
    allowed: int = 0
    blocked: int = 0
    attempts: list[PaymentAttempt] = field(default_factory=list)
    decisions: list[tuple[str, ChargeDecision]] = field(default_factory=list)

    def summary(self):
        return {
            "scanned": self.scanned,
            "due": self.due,
            "allowed": self.allowed,
            "blocked": self.blocked,
            "attempts_created": len(self.attempts),
        }


class Scheduler:
    def __init__(self, subscriptions, config: BypassConfig | None = None):
        self.subscriptions = subscriptions
        self.config = config or BypassConfig()

    def due_subscriptions(self, now: float | None = None):
        now = now if now is not None else time.time()
        return [
            s
            for s in self.subscriptions
            if s.status == SubscriptionStatus.ACTIVE
            and (s.next_billing_at is None or s.next_billing_at <= now)
        ]

    def run_once(self, now: float | None = None) -> SchedulerRun:
        run = SchedulerRun()
        run.scanned = len(self.subscriptions)
        for sub in self.due_subscriptions(now):
            run.due += 1
            # 修复 bug：必须把 now 传进去
            decision = decide_charge(sub, sub.amount, self.config, now=now)
            run.decisions.append((sub.agreement_no, decision))
            if decision.allowed:
                run.allowed += 1
                attempt = PaymentAttempt(
                    subscription_id=sub.agreement_no,
                    amount=sub.amount,
                    currency=sub.currency,
                )
                run.attempts.append(attempt)
            else:
                run.blocked += 1
        return run
