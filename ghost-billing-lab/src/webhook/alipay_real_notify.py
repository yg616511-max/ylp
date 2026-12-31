"""
支付宝异步通知验签（真实）
使用 python-alipay-sdk 的 verify 方法
"""

import os

from alipay import AliPay
from flask import Flask, Response, request

app = Flask(__name__)


def get_client():
    return AliPay(
        appid=os.environ["ALIPAY_APP_ID"],
        app_private_key_string=os.environ["ALIPAY_PRIVATE_KEY"].replace("\\n", "\n"),
        alipay_public_key_string=os.environ["ALIPAY_PUBLIC_KEY"].replace("\\n", "\n"),
        sign_type="RSA2",
        debug=False,
    )


@app.route("/alipay/notify", methods=["POST"])
def notify():
    data = request.form.to_dict()
    signature = data.pop("sign", None)
    if not signature:
        return Response("failure", mimetype="text/plain")

    alipay = get_client()
    # verify 需要原始 sign 和去掉 sign 后的参数字典
    success = alipay.verify(data, signature)
    if not success:
        return Response("failure", mimetype="text/plain")

    # 验签通过后处理业务
    if data.get("trade_status") == "TRADE_SUCCESS":
        # TODO: 更新你的数据库订单状态，幂等处理
        pass
    return Response("success", mimetype="text/plain")
