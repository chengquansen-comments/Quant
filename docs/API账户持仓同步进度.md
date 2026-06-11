# API 读取与账户持仓同步进度

执行日期：2026-06-11

## 已完成

- Bitget 只读 API 已验证可读取 Unified Account 余额；当前只读权限满足余额同步，不触发交易。
- Agent 启动后会发送初始 `DeltaReport` 余额快照，SaaS 端新增账户级 `AccountBalance` 持久化，不再只保留策略组合里的 USDT/BTC。
- `system/status` 现在会根据账户余额快照判断 `api_configured`，并返回 `account_balances`、`account_balance_count`、`last_balance_synced_at_ms`。
- `dashboard` 现在返回 `account_balances`，前端 Agents 页面和 Dashboard 页面会列出全部同步资产，包括 BGB 等非 USDT/BTC 资产。
- 新增测试覆盖 Agent 初始余额快照落库，以及已有账户余额快照时 API 状态应显示已配置。

## 2026-06-11 理财持仓处理

已确认：
- Bitget Unified Account 当前访问 Earn/Savings 相关接口返回 `40085`，Classic Account API 在该账户模式下不可用。
- 现阶段没有可用的只读接口能稳定返回理财持仓。

已执行：
- Agent 不再请求 Earn/Savings 接口，避免持续产生不可用接口日志。
- SaaS 不再保存或返回理财持仓字段，只保留账户余额快照。
- Agents 页面和 Dashboard 页面移除“理财持仓”展示。

## 边界

- API key 仍只存在本地 `config.agent.yaml`，SaaS 数据库只保存余额快照，不保存密钥。
- 交易权限未开启，本阶段只做读取与展示，不下单。
