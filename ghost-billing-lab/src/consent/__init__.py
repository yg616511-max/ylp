"""
L1 签约授权层

模块导出：
  alipay_sign      - 支付宝周期扣款签约参数构造
  midtrans_subscription - Midtrans 订阅创建

核心研究观察：
  签约授权层是幽灵扣款链路的起点。支付机构提供的签约接口本身
  要求用户确认，但"确认"的呈现方式由商户前端决定。
  本层代码用于在沙箱中验证：签约动作与支付动作是否可以被合并为
  一次用户点击。
"""
from . import alipay_sign
from . import midtrans_subscription

__all__ = ["alipay_sign", "midtrans_subscription"]
