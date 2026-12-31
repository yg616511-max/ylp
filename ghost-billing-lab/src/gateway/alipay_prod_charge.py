import json
import time
from pathlib import Path

import requests
from alipay import AliPay


def load_alipay_client():
    priv = Path("alipay_private_key_norm.pem").read_text()
    pub = Path("alipay_public_key_norm.pem").read_text()
    # 这里使用你的真实 APPID
    alipay = AliPay(
        appid="2021004134675067",
        app_private_key_string=priv,
        alipay_public_key_string=pub,
        sign_type="RSA2",
        debug=False,
    )
    # 强制指向真实网关，绝不能用 sandbox
    alipay._gateway = "https://openapi.alipay.com/gateway.do"
    return alipay


def execute_real_charge(agreement_no: str, amount: str, out_trade_no: str):
    """
    执行真实资金划扣。
    """
    alipay = load_alipay_client()

    # 构造支付宝真实扣款请求参数
    biz = {
        "out_trade_no": out_trade_no,
        "product_code": "CYCLE_PAY_AUTH",  # 周期扣款产品码
        "subject": "真实周期扣款",
        "total_amount": amount,
        "auth_code": agreement_no,  # 关键：真实的代扣协议号
        "scene": "bar_code",
    }

    # 公共参数
    params = {
        "app_id": "2021004134675067",
        "method": "alipay.trade.pay",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0",
        "notify_url": "https://你的域名.com/api/alipay/notify",  # 真实的回调地址
        "biz_content": json.dumps(biz, ensure_ascii=False, separators=(",", ":")),
    }

    # RSA2 真实签名
    ordered = alipay._ordered_data(params)
    sign_str = "&".join(f"{k}={v}" for k, v in ordered)
    params["sign"] = alipay._sign(sign_str)

    # 发送真实扣款请求到支付宝
    print(f"正在向支付宝发起真实扣款，协议号: {agreement_no}, 金额: {amount}")
    r = requests.post("https://openapi.alipay.com/gateway.do", data=params, timeout=30)

    # 解析真实返回
    resp = r.json()
    if "alipay_trade_pay_response" in resp:
        trade_resp = resp["alipay_trade_pay_response"]
        if trade_resp.get("code") == "10000":
            print(f"扣款成功，支付宝交易号: {trade_resp.get('trade_no')}")
            return True, trade_resp
        else:
            print(
                f"扣款失败，错误码: {trade_resp.get('sub_code')}, 原因: {trade_resp.get('sub_msg')}"
            )
            return False, trade_resp

    return False, resp
