"""
L1 签约授权层：支付宝周期扣款签约
真实接口：alipay.user.agreement.page.sign
文档依据：支付宝周期扣款 H5 接入指南

控制点标注：
  C1 签约页面是否清晰展示周期/金额 → 参数 period_rule_params 中的 single_amount 对客展示
  C2 用户是否独立确认签约 → 由支付宝收银台页面承担，商户代码无法绕过
  C3 签约回调是否验签 → 见 src/webhook/alipay_notify.py
"""

import os
import time
from decimal import Decimal

# 生产环境应使用官方 SDK（alipay-sdk-python），此处展示参数结构
# pip install alipay-sdk-python

ALIPAY_SANDBOX_GATEWAY = os.getenv(
    "ALIPAY_SANDBOX_GATEWAY", "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
)


def build_sign_request(
    external_agreement_no: str, single_amount: str = "99.00"
) -> dict:
    """
    构造 alipay.user.agreement.page.sign 的请求参数。

    真实调用时，这些参数交给 AlipayClient.pageExecute() 生成自动提交表单。
    此处返回 dict 供测试断言参数正确性。
    """
    if not external_agreement_no:
        raise ValueError("external_agreement_no 必填，商户侧唯一")

    # 金额必须用 Decimal 字符串，避免浮点误差
    amount = Decimal(single_amount)
    if amount <= 0:
        raise ValueError("single_amount 必须大于 0")

    return {
        # 产品码：周期扣款固定为 CYCLE_PAY_AUTH（H5场景）
        # 部分文档标注为 CYCLE_PAY_AUTH_P（小程序/App），以实际开通产品为准
        "personal_product_code": "CYCLE_PAY_AUTH",
        # 签约场景码：需在开放平台产品签约后获取，沙箱测试需替换为实际值
        "sign_scene": os.getenv("ALIPAY_SIGN_SCENE", "INDUSTRY|DEFAULT_SCENE"),
        # 商户侧协议号，唯一且用于幂等
        "external_agreement_no": external_agreement_no,
        # 接入渠道：H5 场景为 ALIPAYAPP
        "access_params": {"channel": "ALIPAYAPP"},
        # 周期管控规则：这是 C1 的核心——金额和周期在签约页面对用户展示
        "period_rule_params": {
            "period_type": "MONTH",
            "period": "1",
            "execute_time": "1",
            "single_amount": str(amount),  # 单次扣款上限，用户可见
        },
        # 异步通知地址：签约成功后支付宝 POST 到此地址，必须验签
        "notify_url": os.getenv(
            "ALIPAY_NOTIFY_URL", "https://your-domain/sandbox/alipay/notify"
        ),
        # 同步跳转：仅用于页面跳转，不能作为签约成功依据
        "return_url": os.getenv(
            "ALIPAY_RETURN_URL", "https://your-domain/sandbox/alipay/return"
        ),
    }


def generate_external_agreement_no(user_id: str) -> str:
    """
    生成商户侧协议号。真实系统中应由服务端在创建业务记录后生成，避免前端伪造。
    """
    return f"AGR_{user_id}_{int(time.time())}"


if __name__ == "__main__":
    # 沙箱自测：打印参数结构，不发起真实请求
    params = build_sign_request(generate_external_agreement_no("test_user_001"))
    import json

    print(json.dumps(params, ensure_ascii=False, indent=2))
