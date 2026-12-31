# YLPay 项目概览报告

## 1. 项目位置
- 根目录: `/root/YLPay`
- 包含源码、数据库、配置和文档等多个子目录。

## 2. 目录结构
```
ghost-billing-lab/
├─ config/
├─ docs/
├─ migrations/
├─ src/
├─ static/
├─ templates/
├─ tests/
├─ agreement/
├─ billing/
├─ consent/
├─ gateway/
├─ ledger/
├─ webhook/
├─ process_billing.py
├─ view_config.py
├─ read_config.py
├─ inspect_config_schema_simple.py
├─ inspect_all_tables.py
├─ requirements.txt
├─ .env
├─ .env.prod
├─ .gitignore
├─ alipay_private_key.pem
├─ alipay_public_key.pem
├─ app_full.py
├─ app_server.py
├─ billing_ghost.db
└─ ... (其他文件)
```

## 3. 数据库信息 (`billing_ghost.db`)
- **表列表**：
  - `agreements` — 0 行
  - `transactions` — 0 行
  - `config` — 1 行
- **config 表内容**：
  - `key`: `auto_scheduler`
  - `value`: `OFF`

## 4. 主要代码文件概览
- `app_full.py` (7.7 KB) – 主入口脚本，可能包含完整业务逻辑。
- `app_server.py` (3.9 KB) – 服务器端实现。
- `sign_page.html` / `sign_page_utf8.html` – 前端签名页面。
- `requirements.txt` – Python 依赖清单。

## 5. 当前状态
- 数据库中 **无交易记录**（`agreements` 与 `transactions` 均为 0 行）。
- `config` 表显示 **自动调度关闭**（`auto_scheduler: OFF`），说明系统目前处于手动操作模式。

## 6. 后续建议
- 若需 **自动化调度**，可修改 `config` 表的 `auto_scheduler` 值为 `ON` 并相应调整代码逻辑。
- 为了 **部署运行编译 APK**，需要明确：
  1. 目标平台（Android）与所需的打包工具（如 **Chaquopy**、**Kivy**、**Cordova** 等）。
  2. 是否使用现有 Python 代码直接打包，或需要额外的前端/包装层。
- 如需进一步 **代码分析**、**性能调试** 或 **APK 编译**，请提供具体的打包工具链或框架信息，以便继续工作。

---  
报告完成，等待后续指示。