"""
支付宝周期扣款真实扣款模块
接口：alipay.trade.pay
关键：auth_code 来自签约成功后保存的协议授权标识，放入 biz_content 内
"""

import os

from alipay import AliPay


def charge_agreement(agreement_no: str, amount: str, out_trade_no: str) -> dict:
    """
    对已签约协议发起扣款。
    金额不得超过签约时约定的 single_amount。
    """
    alipay = AliPay(
        appid=os.environ["ALIPAY_APP_ID"],
        app_private_key_string=os.environ["ALIPAY_PRIVATE_KEY"].replace("\\n", "\n"),
        alipay_public_key_string=os.environ["ALIPAY_PUBLIC_KEY"].replace("\\n", "\n"),
        sign_type="RSA2",
        debug=False,
    )
    alipay._gateway = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"

    result = alipay.api_alipay_trade_pay(
        out_trade_no=out_trade_no,
        product_code="CYCLE_PAY_AUTH",
        subject="周期扣款测试",
        total_amount=amount,
        auth_code=agreement_no,  # 协议号作为授权码传入 biz_content
        scene="bar_code",
    )
    return result
