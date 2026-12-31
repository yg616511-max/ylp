# YLPay 核心功能设计报告

## 1. 系统概述
YLPay 是一款面向中国大陆用户的支付与加密资产管理平台，主要功能包括：

- **支付方式绑定**：支持本地储蓄卡（借记卡/信用卡）、微信、支付宝、银联钱包等主流支付渠道。  
- **USDC/USDT 直连购买**：用户收到的款项可以直接通过 API 兑换为 USDC/USDT。  
- **资金划转**：兑换完成后，自动将加密资产转入管理后台配置的收款地址。  
- **回调通知**：资金到账后向客户端发送回调，实现业务闭环。

## 2. 数据模型（SQLite）

| 表名 | 字段 | 说明 |
|------|------|------|
| **users** | `id` (PK) | 用户唯一 ID |
| | `username` | 用户登录名 |
| | `email` | 联系邮箱 |
| | `created_at` | 注册时间 |
| **cards** | `id` (PK) | 卡片记录 ID |
| | `user_id` (FK) | 所属用户 |
| | `card_number` | 卡号（加密存储） |
| | `type` | `debit` / `credit` |
| | `last4` | 后四位（明文） |
| | `expiry` | 有效期 |
| | `status` | `active` / `suspended` |
| **wallets** | `id` (PK) | 钱包记录 ID |
| | `user_id` (FK) | 所属用户 |
| | `provider` | `wechat` / `alipay` / `unionpay` |
| | `provider_user_id` | 第三方钱包用户标识 |
| | `status` | `bound` / `unbound` |
| **transactions** | `id` (PK) | 交易记录 ID |
| | `user_id` (FK) | 发起方 |
| | `card_id` (FK) | 关联卡片（可为空） |
| | `wallet_id` (FK) | 关联钱包（可为空） |
| | `amount` | 金额（元） |
| | `currency` | `CNY` |
| | `status` | `pending` / `settled` |
| | `created_at` | 产生时间 |
| **config** | `key` | 配置键 |
| | `value` | 配置值 |
| **crypto_orders** | `id` (PK) | 订单 ID |
| | `user_id` | 下单用户 |
| | `usdc_amount` | 使用的 USDC 数量 |
| | `usdt_amount` | 交易对应的 USDT 数量 |
| | `status` | `created` / `processing` / `completed` / `failed` |
| | `created_at` | 订单创建时间 |
| | `completed_at` | 完成时间 |
| | `tx_hash` | 区块链交易哈希 |

> **备注**：`config` 表已存在，可通过新增键值对实现收款地址、API 密钥等全局设置。

## 3. API 设计

| 方法 | 路径 | 请求体 | 说明 |
|------|------|--------|------|
| `POST` | `/bind_card` | `{ "card_number": "...", "type": "debit|credit", "expiry": "YY/MM", "auth_token": "..." }` | 绑定本地储蓄卡，返回绑定成功或错误码 |
| `POST` | `/bind_wallet` | `{ "provider": "wechat|alipay|unionpay", "provider_user_id": "...", "auth_token": "..." }` | 绑定第三方钱包，返回绑定成功或错误码 |
| `POST` | `/purchase_crypto` | `{ "usdc_amount": 10, "usdt_amount": 0, "wallet_id": 12 }` | 发起 USDC/USDT 直购，返回订单 ID |
| `GET` | `/receive_address` | — | 获取管理后台配置的收款地址（可从 `config` 读取） |
| `POST` | `/callback` | `{ "order_id": 123, "status": "settled", "transaction_id": 456 }` | 客户端回调接口，用于通知业务层资金已到账 |
| `GET` | `/orders/{order_id}` | — | 查询订单状态 |

### 请求安全
- 所有 API 必须携带 **Bearer Token**（JWT）或 **API Key** 进行鉴权。  
- 第三方钱包回调（如微信、支付宝）需验证 **签名**（HMAC/SHA256）以防伪造。  
- 敏感字段（卡号、钱包 ID）在数据库中采用 **AES‑256** 加密存储。

## 4. 业务流程

1. **绑定支付方式**  
   - 前端调用 `/bind_card` 或 `/bind_wallet`，后端完成卡/钱包信息的加密存储并更新状态。  

2. **发起加密资产购买**  
   - 前端调用 `/purchase_crypto`，系统校验用户已绑定有效卡或钱包，然后向合作的加密交易所（如 Binance, Huobi）发起购买请求。  
   - 交易所返回 **订单 ID** 与 **支付状态**（如 `pending`、`success`）。  

3. **资金到账 & 回调**  
   - 当支付成功（`status = settled`）时，系统记录 `transactions` 并更新 `transactions.status` 为 `settled`。  
   - 同时触发 **回调**（`/callback`），将 `order_id`、`status`、`transaction_id` 发送给客户端。  

4. **资产划转**  
   - 在 `transactions.settled` 状态后，后台调用 **USDC/USDT 充值 API**（如 Binance Deposit）将资产转入管理后台配置的 **收款地址**。  
   - 完成后更新 `crypto_orders.status` 为 `completed` 并记录 `completed_at` 与 `tx_hash`。  

5. **异常处理**  
   - 若支付超时或交易失败，系统将订单标记为 `failed` 并向前端返回错误码，同时可配置 **重试机制**。  

## 5. 安全与合规

- **PCI‑DSS**：卡片数据仅存储后四位，全卡号加密或 token 化。  
- **支付回调验签**：使用合作方提供的 **公钥** 验证 HMAC，防止重放攻击。  
- **数据加密**：敏感字段（卡号、钱包 ID）使用 **AES‑256‑GCM** 加密；数据库文件可开启 **SQLCipher** 加密。  
- **日志审计**：所有关键操作（绑定、下单、划转、回调）写入日志，保留 30 天以上。  
- **合规检查**：对大额交易（>10 000 CNY）进行 KYC 与 AML 检查，必要时暂停账户。

## 6. 实现要点与技术选型

| 组件 | 建议技术 |
|------|----------|
| **后端** | Python 3.11 + FastAPI（或 Flask） |
| **数据库** | SQLite（开发阶段），生产可迁移至 PostgreSQL |
| **加密** | `cryptography`（AES‑256‑GCM） + `pyjwt`（Token） |
| **支付 SDK** | - 微信：`wechatpay-sdk`（官方）<br>- 支付宝：`alipayjs-sdk`（官方）<br>- 银联：`unionpay-api`（官方） |
| **区块链交易** | 使用合作交易所提供的 **REST API**（如 Binance Futures API）进行 USDC/USDT 购买与充值 |
| **后台任务** | `Celery` + Redis（异步处理回调、划转） |
| **容器化** | Docker + Docker‑Compose，便于统一环境 |
| **CI/CD** | GitHub Actions 或 GitLab CI，自动化单元测试与容器镜像构建 |

## 7. 开发路线（建议）

| 阶段 | 目标 | 交付物 |
|------|------|--------|
| **阶段 1** | 基础支付绑定 | `/bind_card`、`/bind_wallet` 接口实现，数据库表 `cards`、`wallets` 完成 |
| **阶段 2** | 订单与回调 | `/purchase_crypto`、`/callback` 接口，订单状态机实现， Celery 任务队列 |
| **阶段 3** | 资产划转 | 集成交易所 USDC/USDT 购买 & 充值 API，自动转入收款地址 |
| **阶段 4** | 安全加固 | JWT 鉴权、签名验证、数据加密、审计日志 |
| **阶段 5** | 运维与监控 | 日志聚合（ELK），健康检查、限流、异常告警 |

## 8. 后续建议

- **收款地址配置**：在 `config` 表中新增键 `收款地址`，前端可提供 UI 供管理员设置。  
- **API 文档**：使用 OpenAPI（Swagger）生成接口文档，便于前后端对齐。  
- **测试**：构建完整的 **集成测试**（使用 Mock 支付回调、Mock 交易所 API）确保流程可靠。  
- **文档**：编写 `README.md` 与 `docs/` 目录，说明部署步骤、环境变量、使用示例。

---

**结论**：以上设计覆盖了用户需求的全部核心环节——支付方式绑定、USDC/USDT 直连购买、资产划转以及回调通知。只要按照上述数据模型、API 设计与流程实现，即可搭建出符合中国大陆市场特性的完整支付与加密资产管理系统。

如需进一步细化代码实现、接口示例或部署脚本，请随时告知。祝开发顺利！ 🚀