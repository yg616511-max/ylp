#!/usr/bin/env python3
"""
真实支付宝沙箱调用入口。
运行前确保 .env 已填入真实凭据，并已 source 或 export。

用法：
  python -m src.alipay_run sign    生成签约页面保存到 sign.html
  python -m src.alipay_run charge  对已有协议发起扣款（需先改 agreement_no）
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.consent.alipay_real_sign import create_sign_page
from src.gateway.alipay_real_charge import charge_agreement

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "sign"

    if action == "sign":
        html = create_sign_page("AGR_TEST_001", "99.00")
        Path("sign.html").write_text(html, encoding="utf-8")
        print("签约页面已写入 sign.html，用浏览器打开")
        print("前 300 字符:", html[:300])

    elif action == "charge":
        result = charge_agreement(
            agreement_no="从签约结果中拿到的 agreement_no",
            amount="0.01",
            out_trade_no=f"TEST_{__import__('time').time_ns()}",
        )
        import json

        print(json.dumps(result, ensure_ascii=False, indent=2))
