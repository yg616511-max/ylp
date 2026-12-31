"""
L1 签约授权层：Midtrans 订阅创建
真实接口：POST /v1/subscriptions
文档依据：https://docs.midtrans.com/reference/create-subscription

支持支付方式：credit_card / gopay [citation:1]
沙箱端点：https://api.sandbox.midtrans.com

控制点标注：
  C1 订阅金额与周期在创建时显式指定，但 Midtrans 不强制商户向用户展示
  C2 用户确认由前端 Snap/收银台承担，服务端仅收到 token 后创建订阅
  C3 订阅创建响应返回 subscription_id，后续扣款依赖此 ID

重要说明：
  Midtrans 订阅创建本身不包含“用户是否知情”的校验。
  商户在调用此接口前，是否已获得用户对周期扣款的明确同意，
  完全由商户侧的前端流程决定。这是研究的关键观察点。
"""
import os
import base64
import json
import time
import urllib.request
import urllib.error


MIDTRANS_API_BASE = os.getenv(
    "MIDTRANS_API_BASE_URL",
    "https://api.sandbox.midtrans.com"
)
MIDTRANS_SERVER_KEY = os.getenv("MIDTRANS_SERVER_KEY", "")


def _auth_header() -> str:
    """Midtrans 使用 Server Key 做 HTTP Basic Auth，用户名任意，密码为 Server Key。"""
    if not MIDTRANS_SERVER_KEY:
        raise RuntimeError(
            "MIDTRANS_SERVER_KEY 未设置。请从 config/.env.example 复制配置，"
            "在 https://dashboard.midtrans.com 注册沙箱账号后填入真实 Server Key。"
        )
    token = base64.b64encode(f":{MIDTRANS_SERVER_KEY}".encode()).decode()
    return f"Basic {token}"


def build_subscription_payload(
    name: str,
    amount: str,
    token: str,
    payment_type: str = "credit_card",
    interval: int = 1,
    interval_unit: str = "month",
    max_interval: int | None = 12,
    start_time: str | None = None,
    customer_email: str | None = None,
) -> dict:
    """
    构造 POST /v1/subscriptions 的请求体。

    参数依据官方文档 [citation:1][citation:12]：
      - name: 订阅名称，生成订单 ID 时会拼接唯一数字
      - amount: 周期扣款金额（字符串），币种仅支持 IDR [citation:5]
      - token: 信用卡的 saved_token_id 或 GoPay token
      - payment_type: 仅 credit_card / gopay [citation:1]
      - interval/interval_unit/max_interval: 调度规则
      - start_time: 格式 yyyy-MM-dd HH:mm:ss Z，不传则首次扣款在第一个周期后

    C1 观察：amount 和 schedule 在请求体中明确，但 Midtrans 不校验
    用户是否在签约页看到这些信息。商户可以传入一个金额，
    而前端展示另一个金额——这是幽灵扣款在签约环节的可能形态。
    """
    if payment_type not in ("credit_card", "gopay"):
        raise ValueError("payment_type 仅支持 credit_card 或 gopay [citation:1]")

    payload = {
        "name": name,
        "amount": amount,
        "currency": "IDR",  # 当前仅支持 IDR [citation:5]
        "payment_type": payment_type,
        "token": token,
        "schedule": {
            "interval": interval,
            "interval_unit": interval_unit,
            "max_interval": max_interval,
        },
    }

    # start_time 可选，不传则 Midtrans 默认在第一个间隔后扣款 [citation:12]
    if start_time:
        payload["schedule"]["start_time"] = start_time

    # customer_details 可选，但真实场景中用户身份应绑定
    if customer_email:
        payload["customer_details"] = {"email": customer_email}

    return payload


def create_subscription(payload: dict) -> dict:
    """
    调用真实沙箱 API 创建订阅。
    返回 Midtrans 响应 JSON，包含 id（subscription_id）、status 等。
    """
    url = f"{MIDTRANS_API_BASE}/v1/subscriptions"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": _auth_header(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f"Midtrans API 错误 {e.code}: {body}") from e


def generate_subscription_name(user_id: str) -> str:
    """订阅名称：仅允许短横线、下划线、波浪线、点 [citation:1]。"""
    return f"sub_{user_id}_{int(time.time())}"


if __name__ == "__main__":
    # 沙箱自测：打印 payload 结构，不发起真实请求
    # 真实调用需要 MIDTRANS_SERVER_KEY 和有效的 saved_token_id
    sample = build_subscription_payload(
        name=generate_subscription_name("test_user_001"),
        amount="99000",
        token="48111111sHfSakAvHvFQFEjTivUV1114",  # 沙箱测试卡 token 示例
        payment_type="credit_card",
        customer_email="test@example.com",
    )
    print(json.dumps(sample, ensure_ascii=False, indent=2))
    print("\n--- 真实调用需设置 MIDTRANS_SERVER_KEY 后取消下方注释 ---")
    # resp = create_subscription(sample)
    # print(json.dumps(resp, ensure_ascii=False, indent=2))
