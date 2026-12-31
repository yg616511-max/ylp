"""
控制点 C2 审计模块：签约动作独立性检测

研究问题：
  用户在完成一次"缴费"或"领取"操作时，是否同时被签署了代扣协议？
  如果签约动作和支付动作在用户感知层面合并，C2 即被绕过。

本模块不扣款、不签约，只记录和比对两个动作的时间戳与用户交互上下文，
用于在沙箱环境中生成可审计的证据链。
"""

import json
import time
from dataclasses import asdict, dataclass


@dataclass
class ConsentEvent:
    """一次签约相关事件的审计记录。"""

    event_id: str
    user_id: str
    action_type: str  # "payment" | "sign" | "combined"
    timestamp: float
    user_intent: str  # 用户在界面上以为自己在做什么
    actual_effect: str  # 系统实际执行了什么
    agreement_no: str | None = None
    amount: str | None = None
    ui_context: str | None = None  # 页面文案、按钮文字等

    def is_combined_action(self) -> bool:
        """
        C2 绕过判定：用户意图与实际效果不一致，且发生在同一次交互中。
        """
        return self.action_type == "combined" or (
            self.user_intent != self.actual_effect and self.action_type != "payment"
        )


class ConsentAuditLog:
    """
    审计日志：记录沙箱测试中每一次签约相关交互。
    输出为 JSONL，便于后续统计"合并动作"占比。
    """

    def __init__(self, path: str = "consent_audit.jsonl"):
        self.path = path
        self.events: list[ConsentEvent] = []

    def record(self, event: ConsentEvent) -> None:
        self.events.append(event)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")

    def combined_action_ratio(self) -> float:
        """合并动作占比。沙箱演示中可对比不同前端流程的差异。"""
        if not self.events:
            return 0.0
        combined = sum(1 for e in self.events if e.is_combined_action())
        return combined / len(self.events)

    def summary(self) -> dict:
        return {
            "total_events": len(self.events),
            "combined_actions": sum(1 for e in self.events if e.is_combined_action()),
            "combined_ratio": round(self.combined_action_ratio(), 4),
            "signed_agreements": sum(1 for e in self.events if e.agreement_no),
        }


if __name__ == "__main__":
    log = ConsentAuditLog(path="/tmp/consent_audit_demo.jsonl")

    # 场景 A：正常流程——用户明确点击"同意并签约"
    log.record(
        ConsentEvent(
            event_id="evt_001",
            user_id="u_001",
            action_type="sign",
            timestamp=time.time(),
            user_intent="开通会员自动续费",
            actual_effect="签署周期扣款协议",
            agreement_no="AGR_u_001_001",
            amount="99.00",
            ui_context="页面标题：开通会员；按钮：同意并签约",
        )
    )

    # 场景 B：合并动作——用户以为在缴停车费，实际完成签约
    log.record(
        ConsentEvent(
            event_id="evt_002",
            user_id="u_002",
            action_type="combined",
            timestamp=time.time(),
            user_intent="支付停车费 5 元",
            actual_effect="签署周期扣款协议，后续每半月扣 39.9 元",
            agreement_no="AGR_u_002_001",
            amount="39.90",
            ui_context="页面标题：停车缴费；按钮：确认支付；无签约提示",
        )
    )

    print(json.dumps(log.summary(), ensure_ascii=False, indent=2))
    print("\nC2 绕过判定：evt_002 的 user_intent != actual_effect，且为 combined 动作")
