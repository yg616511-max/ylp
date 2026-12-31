import os

from alipay import AliPay


def build_alipay_client():
    return AliPay(
        appid=os.environ["ALIPAY_APP_ID"],
        app_notify_url=os.environ.get(
            "ALIPAY_NOTIFY_URL", "https://your-domain/alipay/notify"
        ),
        app_private_key_string=os.environ["ALIPAY_PRIVATE_KEY"].replace("\\n", "\n"),
        alipay_public_key_string=os.environ["ALIPAY_PUBLIC_KEY"].replace("\\n", "\n"),
        sign_type="RSA2",
        debug=False,
    )


def create_sign_page(external_agreement_no, single_amount="99.00"):
    alipay = build_alipay_client()
    alipay._gateway = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    order_string = alipay.api_alipay_trade_page_pay(
        out_trade_no=external_agreement_no,
        total_amount=single_amount,
        subject="测试签约",
        return_url=os.environ.get("ALIPAY_RETURN_URL", "https://your-domain/return"),
        notify_url=os.environ.get(
            "ALIPAY_NOTIFY_URL", "https://your-domain/alipay/notify"
        ),
    )
    return alipay._gateway + "?" + order_string
