import json
import time
from pathlib import Path

import requests
from alipay import AliPay


def build_alipay_client():
    priv = Path("alipay_private_key_norm.pem").read_text()
    pub = Path("alipay_public_key_norm.pem").read_text()
    alipay = AliPay(
        appid="2021004134675067",
        app_private_key_string=priv,
        alipay_public_key_string=pub,
        sign_type="RSA2",
        debug=False,
    )
    alipay._gateway = "https://openapi.alipay.com/gateway.do"
    return alipay


def generate_real_sign_form(user_id: str, plan_amount: str, period_days: int) -> str:
    """
    生成真实的支付宝签约 HTML 表单。
    参数说明：
      - user_id: 你系统里的用户唯一标识
      - plan_amount: 单次扣款金额 (例如 "39.90")
      - period_days: 扣款周期天数 (例如 15)
    """
    alipay = build_alipay_client()

    # 商户侧外部协议号，必须唯一
    external_agreement_no = f"AGR_{user_id}_{int(time.time())}"

    biz = {
        "personal_product_code": "CYCLE_PAY_AUTH",  # 周期扣款产品码
        "sign_scene": "INDUSTRY|DEFAULT_SCENE",
        "external_agreement_no": external_agreement_no,
        "access_params": {"channel": "ALIPAYAPP"},
        "period_rule_params": {
            "period_type": "DAY",
            "period": str(period_days),
            "execute_time": time.strftime(
                "%Y-%m-%d", time.localtime(time.time() + 86400)
            ),  # 首次扣款时间
            "single_amount": plan_amount,
        },
    }

    params = {
        "app_id": "2021004134675067",
        "method": "alipay.user.agreement.page.sign",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0",
        # 这里填你真实的公网回调地址，签约成功后支付宝会带着 agreement_no 跳回来
        "return_url": "https://你的域名.com/api/sign_return",
        "notify_url": "https://你的域名.com/api/alipay/notify",
        "biz_content": json.dumps(biz, ensure_ascii=False, separators=(",", ":")),
    }

    ordered = alipay._ordered_data(params)
    params["sign"] = alipay._sign("&".join(f"{k}={v}" for k, v in ordered))

    # 发送到支付宝，返回的是一个包含自动提交表单的 HTML 字符串
    r = requests.post("https://openapi.alipay.com/gateway.do", data=params, timeout=30)
    return r.text  # 这段 HTML 直接输出给浏览器，就会跳到支付宝收银台
