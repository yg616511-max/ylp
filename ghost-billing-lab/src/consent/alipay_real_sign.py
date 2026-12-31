import os
from alipay import AliPay


def build_alipay_client():
    return AliPay(
        appid=os.environ["ALIPAY_APP_ID"],
        app_notify_url=os.environ.get("ALIPAY_NOTIFY_URL", "https://your-domain/alipay/notify"),
        app_private_key_string=os.environ["ALIPAY_PRIVATE_KEY"].replace("\n", "
"),
        alipay_public_key_string=os.environ["ALIPAY_PUBLIC_KEY"].replace("\n", "
"),
        sign_type="RSA2",
        debug=False,
    )


def create_sign_page(external_agreement_no, single_amount="99.00"):
    alipay = build_alipay_client()
    alipay._gateway = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    return alipay.api_alipay_user_agreement_page_sign(
        personal_product_code="CYCLE_PAY_AUTH",
        sign_scene=os.environ.get("ALIPAY_SIGN_SCENE", "INDUSTRY|DEFAULT_SCENE"),
        external_agreement_no=external_agreement_no,
        access_params={"channel": "ALIPAYAPP"},
        period_rule_params={
            "period_type": "DAY",
            "period": "7",
            "execute_time": "2026-12-01",
            "single_amount": single_amount,
        },
        notify_url=os.environ.get("ALIPAY_NOTIFY_URL"),
        return_url=os.environ.get("ALIPAY_RETURN_URL"),
    )
