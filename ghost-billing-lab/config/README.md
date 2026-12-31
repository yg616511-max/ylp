# 沙箱配置获取指引

## 优先级说明

| 通道 | 自助注册 | 可验证能力 | 推荐度 |
|---|---|---|---|
| Midtrans | 是 | 订阅创建、周期扣款、webhook | ★★★★★ |
| 支付宝 | 是（需实名） | 签约、单笔支付、异步通知（周期扣款权限需确认） | ★★★★ |
| 华为支付 | 否（需联系工程师） | 支付、免密代扣 | ★★★ |
| 微信支付 | 否（无沙箱） | 仅付款码仿真，无代扣 | 不适用 |

## Midtrans 获取步骤
1. 访问 https://dashboard.midtrans.com/register 注册
2. 登录后切换到 Sandbox 环境
3. Settings → Access Keys → 复制 Server Key 和 Client Key
4. 填入 .env 的 MIDTRANS_SERVER_KEY 和 MIDTRANS_CLIENT_KEY

## 支付宝获取步骤
1. 使用实名认证的支付宝账号登录 https://open.alipay.com
2. 控制台 → 沙箱 → 应用信息
3. 复制 APPID、应用私钥、支付宝公钥
4. 填入 .env 对应字段

## 华为支付
1. 访问 https://developer.huawei.com/consumer/cn/doc/doccenter-capabilities/payment-sandbox-test
2. 通过工单或联系对接人申请沙箱配置
3. 等待工程师返回商户号、证书ID、测试账号信息

## 重要提醒
- 本项目代码不会包含任何硬编码密钥
- .env 文件已被 .gitignore 排除，不会被提交
- 沙箱密钥泄露不会造成真实资金损失，但仍应妥善保管
