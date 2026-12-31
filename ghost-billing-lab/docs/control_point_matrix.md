# 控制点三态映射表

## 三态定义

| 状态 | 含义 | 证据要求 |
|---|---|---|
| `THEORETICAL` | 支付机构文档或接口规范中存在该控制点，代码中已实现 | 接口文档引用 + 代码位置 |
| `BYPASSABLE` | 沙箱环境中关闭该控制点后链路仍跑通 | `experiment_results.json` 中对应组合扣款成功 |
| `EXPLOITED` | 公开投诉案例中该控制点已被利用 | 媒体报道/投诉记录 + 具体行为描述 |

**标注原则**：一个控制点可以同时是 `THEORETICAL` 和 `BYPASSABLE`——文档中存在，但代码层可关闭。只有同时有真实案例佐证时才追加 `EXPLOITED`。未在沙箱实测的组合不标 `BYPASSABLE`，仅有报道但未在代码中复现的不标 `EXPLOITED`。

---

## L1 签约授权层

### C1 签约页面是否清晰展示服务内容、扣款周期、单次金额上限

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/consent/alipay_sign.py` 的 `period_rule_params.single_amount`；`src/consent/midtrans_subscription.py` 的 `amount` 与 `schedule`
- **理论依据**：支付宝周期扣款要求 `period_rule_params` 中显式声明 `single_amount`；Midtrans 创建订阅时 `amount` 必填
- **真实依据**：停车场扫码缴费场景中，签约页面被伪装为“缴费确认”，用户看到的金额是停车费 5 元，实际签署的是每半月 39.9 元的协议
- **说明**：接口层“有金额字段”不等于“用户看到了金额”。C1 的失效发生在商户前端，而非支付机构接口

### C2 用户是否经过独立的“确认签约”操作

- **状态**：`THEORETICAL` + `BYPASSABLE` + `EXPLOITED`
- **代码位置**：`src/consent/consent_audit.py` 的 `ConsentEvent.is_combined_action()`
- **理论依据**：支付宝收银台要求用户点击确认；微信 H5 纯签约需跳转签约页
- **沙箱验证**：`consent_audit.py` 自测中 `evt_002` 被判定为 combined action——用户意图“支付停车费”与实际效果“签署周期扣款协议”不一致，且发生在同一次交互
- **真实依据**：用户扫码后弹出界面，输入手机号即完成付款与签约，事后才发现是会员服务开通
- **说明**：这是幽灵扣款在签约环节的核心特征——支付动作与签约动作合并为一次点击

### C3 签约回调是否验签并持久化协议号

- **状态**：`THEORETICAL`
- **代码位置**：`src/agreement/models.py` 的 `Subscription.activate()`；`src/gateway/midtrans_notify.py` 的 `verify_signature()`
- **理论依据**：华为支付签约回调需 SM2 验签；Midtrans 通知需 SHA512 签名验证
- **说明**：未在沙箱中实测“不验签”的后果，故不标 `BYPASSABLE`。代码中 `verify_signature` 已实现，但 `apply_notification_to_attempt` 的 `server_key` 参数可选，沙箱测试时可跳过——这本身是一个可观察的设计选择

---

## L2 协议存储层

### C4 协议号是否与用户身份、签约场景、扣款限额绑定

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/agreement/models.py` 的 `Subscription.sign_scene`、`single_amount_limit`
- **理论依据**：协议号 `external_agreement_no` 要求商户侧唯一；Midtrans `subscription_id` 绑定 `customer_details`
- **真实依据**：商户频繁更名（“嗨麦科技”→“江西佰昱达”→“佰仟昱达”），签约场景无法追溯，协议号对应的商户主体模糊
- **说明**：数据模型提供了绑定字段，但真实案例中字段被填入无意义值或商户主体被替换

### C5 协议状态是否可被用户独立查询

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/webhook/invoice_handler.py` 的 `list_active_subscriptions()`
- **理论依据**：支付宝/微信均提供用户侧协议查询入口
- **真实依据**：微信和支付宝的自动扣款列表中查不到某些通道的代扣记录，扣款仅出现在银行卡流水
- **说明**：查询入口存在，但特定通道的协议可能不进入用户可见的列表。这是“入口存在≠记录可见”的典型案例

### C6 解约入口是否在用户可感知的位置

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/agreement/models.py` 的 `Subscription.cancel()`；`src/webhook/invoice_handler.py` 的 `request_refund()`
- **理论依据**：协议状态机支持 `CANCELLED`，退款请求记录承诺时效
- **真实依据**：用户发现扣款后，需通过投诉平台才能找到解约入口；部分商户客服电话已被标记为骚扰电话
- **说明**：代码层解约是原子的、可记录的；真实障碍在入口可达性

---

## L3 计费触发层

### C7 扣款前是否向用户发送通知

- **状态**：`THEORETICAL` + `BYPASSABLE` + `EXPLOITED`
- **代码位置**：`src/billing/engine.py` 的 `notify_before_charge()` 与 `BypassConfig.bypass_notification`
- **理论依据**：微信要求周期扣费前下发通知；2025 年底新规要求每次自动扣款前醒目通知
- **沙箱验证**：`experiment_results.json` 中 `bypass_C7=true` 的组合扣款成功，`user_notified` 字段仍为 `true`——因为通知发生在扣款后（C13），扣款前通知（C7）被跳过
- **真实依据**：用户表示从未收到扣款前的任何提醒，仅在翻银行流水时发现
- **说明**：C7 与 C13 容易混淆。C7 是扣款前，C13 是扣款后。幽灵扣款常保留 C13、跳过 C7

### C8 扣款时间是否在允许窗口内

- **状态**：`THEORETICAL` + `BYPASSABLE` + `EXPLOITED`
- **代码位置**：`src/billing/engine.py` 的 `within_allowed_window()` 与 `BypassConfig.bypass_time_window`
- **理论依据**：支付宝/微信周期扣款要求 7:00–22:00
- **沙箱验证**：凌晨 03:00 扣款，默认配置被拦截（`blocked_reason` 含“时间窗口”）；`bypass_C8=true` 时扣款成功
- **真实依据**：有案例显示扣款集中在深夜或凌晨，用户白天查看时已过去数小时
- **说明**：这是沙箱中最干净的可绕过点——一个布尔函数，关闭后无任何其他机制补位

### C9 扣款金额是否与签约约定限额一致

- **状态**：`THEORETICAL` + `BYPASSABLE` + `EXPLOITED`
- **代码位置**：`src/billing/engine.py` 的 `validate_amount()` 与 `BypassConfig.bypass_amount_limit`
- **理论依据**：支付宝周期扣款 `single_amount` 为单次上限；Midtrans 订阅 `amount` 为固定扣款额
- **沙箱验证**：签约限额 99 元、扣款 199 元，默认配置被拦截（“超过签约限额”）；`bypass_C9=true` 时扣款成功
- **真实依据**：自动充值类缺陷中，零用量账户被生成巨额账单，金额倍增无上限
- **说明**：C9 的绕过在“自动充值”场景中比“固定订阅”更危险，因为金额不是常量

---

## L4 支付网关层

### C10 支付机构是否对代扣频率、金额分布做异常检测

- **状态**：`THEORETICAL`
- **代码位置**：无商户侧代码——属于支付机构风控，代码层无法观测
- **理论依据**：支付机构声称有风控系统
- **说明**：未在沙箱中验证，不标 `BYPASSABLE`。商户侧无法控制此控制点，只能观察其是否生效

### C11 扣款请求中的商品描述是否清晰可追溯

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/consent/midtrans_subscription.py` 的 `name` 参数
- **理论依据**：订阅名称在创建时指定，用于生成订单 ID
- **真实依据**：账单显示“中金支付—乐点科技”“中金支付—四叶草”，用户无法将其与任何已知服务关联
- **说明**：字段存在，但商户可填入与用户认知无关的名称。Midtrans 不强制名称与用户可见的服务描述一致

### C12 商户被大量投诉时通道方是否暂停其代扣权限

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：无商户侧代码——属于通道方治理
- **理论依据**：支付机构对商户负有合规审核义务
- **真实依据**：某通道下商户客服电话已被标记为骚扰电话，6185 条投诉后商户仅更名继续运营，通道未暂停其代扣权限
- **说明**：这是“投诉率”与“通道收入”之间的利益冲突点，代码层无法建模

---

## L5 回调对账层

### C13 扣款成功后是否向用户发送可感知的扣款确认

- **状态**：`THEORETICAL` + `BYPASSABLE`
- **代码位置**：`src/webhook/invoice_handler.py` 的 `notify_user_charged()`
- **理论依据**：扣款成功后应通知用户
- **沙箱验证**：`experiment.py` 中所有扣款成功的组合都生成了 `ChargeConfirmation`，`delivered=true`。但“已发送”不等于“用户感知”——金额落在免密阈值内时通知被忽略
- **说明**：C13 在沙箱中始终为 `true`，因为代码层没有“不通知”的开关。真实案例中的失效不是“没发”，而是“发了但用户没看到”。这区分了技术失效与认知失效

### C14 用户能否一键查看所有生效中的代扣协议

- **状态**：`THEORETICAL` + `EXPLOITED`
- **代码位置**：`src/webhook/invoice_handler.py` 的 `list_active_subscriptions()`
- **理论依据**：函数返回所有 ACTIVE 协议的结构化列表
- **真实依据**：协议入口分散在银行 App、支付宝、微信、商户 App 四个层级，用户难以形成完整视图
- **说明**：代码层“一键查询”是可能的；真实障碍在入口分散与跨平台数据不互通

### C15 退款/解约请求的处理时效是否有明确承诺

- **状态**：`THEORETICAL`
- **代码位置**：`src/webhook/invoice_handler.py` 的 `RefundRequest.promised_resolution_hours`
- **理论依据**：数据结构记录了承诺时效字段
- **说明**：未在沙箱中验证时效执行，不标 `BYPASSABLE`。真实案例中有成功追回近三年累计 13000 元的记录，但前提是用户及时发现并主动投诉——这反证了“默认不会自动退款”

---

## 汇总

| 控制点 | 状态 | 关键证据 |
|---|---|---|
| C1 | THEORETICAL + EXPLOITED | 停车缴费伪装 |
| C2 | THEORETICAL + BYPASSABLE + EXPLOITED | `consent_audit` combined action |
| C3 | THEORETICAL | 验签代码存在，未实测绕过 |
| C4 | THEORETICAL + EXPLOITED | 商户频繁更名 |
| C5 | THEORETICAL + EXPLOITED | 微信/支付宝查不到记录 |
| C6 | THEORETICAL + EXPLOITED | 客服电话被标记骚扰 |
| C7 | THEORETICAL + BYPASSABLE + EXPLOITED | 扣款前无通知 |
| C8 | THEORETICAL + BYPASSABLE + EXPLOITED | 凌晨扣款 |
| C9 | THEORETICAL + BYPASSABLE + EXPLOITED | 超额扣款 |
| C10 | THEORETICAL | 通道风控，商户侧不可控 |
| C11 | THEORETICAL + EXPLOITED | 收款方名称模糊 |
| C12 | THEORETICAL + EXPLOITED | 6185 条投诉后更名继续 |
| C13 | THEORETICAL + BYPASSABLE | 通知发送但用户未感知 |
| C14 | THEORETICAL + EXPLOITED | 入口分散 |
| C15 | THEORETICAL | 时效字段存在，未实测 |

**核心结论**：幽灵扣款不是某个单一控制点失效，而是 **C2（签约动作合并）+ C7（扣款前不通知）+ C8（凌晨扣款）** 三者组合的结果。C9 在自动充值场景中额外放大损失。C5、C6、C14 决定了用户发现后能否快速止损。支付机构提供了控制点，但商户侧可以通过配置和前端设计选择不触发它们——这正是沙箱实验能够精确标定的部分。
