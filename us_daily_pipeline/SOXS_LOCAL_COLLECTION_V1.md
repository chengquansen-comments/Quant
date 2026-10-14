# SOXS 本地采集与 ChatGPT 分析交接｜v1.0

## 目标与已冻结边界

- 运行于 Windows 本机，不依赖 GitHub Actions 排队；现有 Actions 仍可作为手动验收入口。
- 唯一生产行情源：Alpaca SIP，日线 `adjustment=split`；SOXS/SOXX/QQQ 三标的；禁止 IEX 或其他来源静默替代。
- 本地数据：`us_daily_pipeline/output/soxs/`，原始三 CSV 为唯一价格事实源。
- 只输出观察数据和审计结果，`orders_enabled=false`。冻结 v1.9 账户引擎未部署，不生成 v1.9 交易信号、不伪造持仓。
- v11.2 冻结回放的价格锚点和 2026-08-07 起 NYSE 交易日连续性仍由原 `soxs_forward_bridge.py` 验证。

## 增量采集

`US_INCREMENTAL=1` 时，仅 SOXS/SOXX/QQQ 生效；其他美股任务保持原全量采集行为。

1. 读取上一轮 `alpaca_audit.json`、`soxs_forward_audit.json`、`soxs_monitor_indicators.json` 与三 CSV。
2. 核对 SIP/split、SHA256、冻结锚点、交易日连续性、数据日期与行数；不满足则明确打印 `ALPACA_CACHE_REJECTED_FULL_BACKFILL` 并执行全量重采。
3. 若已覆盖最新完整 NYSE 交易日，输出 `ALPACA_INCREMENTAL_UP_TO_DATE`，不再重复下载历史。
4. 若有新交易日，从上一数据日往前 45 个自然日重新拉取，以最多 30 自然日的 HTTP 窗口请求。
5. 对重叠日期逐日核对 OHLCV；发现修改、漏日、SIP 失败则阻断，**不得悄悄合并修订后的价格**。正常情况下保留原始历史并追加新日线。
6. 三标的均通过才替换价格 CSV；后续重新执行冻结桥接、监控指标和摘要导出。

首次没有完整审计缓存时会全量拉取。任何价格修订需要人工核验拆股与数据口径，不能把失败视为交易信号。

## Windows 本地运行

当前 Runner 的工作目录示例：`H:\action-runner\_work\Quant\Quant`。工作流成功执行后，该目录已有 Python 虚拟环境 `.venv-soxs`；下一次工作流会将新增的本地脚本一并下载到 `us_daily_pipeline`。

1. 在 Windows 当前用户的环境变量中配置 `APCA_API_KEY_ID` 和 `APCA_API_SECRET_KEY`。**不要将密钥写进 PowerShell 文件、GitHub 仓库或同步文件夹**。重新打开终端/任务运行进程以加载环境变量。
2. 手动运行：
   ```powershell
   cd H:\action-runner\_work\Quant\Quant
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\us_daily_pipeline\run_soxs_local.ps1
   ```
3. 安装 Windows 计划任务（示例为电脑本地时区 08:00；若电脑不在亚洲，应自行选择适当的美股盘后时间）：
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\us_daily_pipeline\install_soxs_local_task.ps1 -At '08:00'
   ```
4. 计划任务使用当前用户交互式登录身份运行，**用户必须已登录 Windows**。电脑还需开机联网。可在任务计划程序查看 `Quant-SOXS-SIP-Daily`，日志位于 `output/soxs/logs`。

若无 `.venv-soxs`，先创建 Python 3.11 虚拟环境并安装 `numpy==1.26.4`、`pandas==2.2.3`、`exchange_calendars>=4,<5`、`tzdata`。现有 GitHub Windows workflow 会自动创建它。

## ChatGPT 读取

生成 `output/soxs/soxs_chatgpt_snapshot.json`，包含：
- 最新完整交易日、最新完整周；
- 三标的日线/周线技术指标和 SOXX 相对 QQQ 强度；
- 原始文件哈希、桥接哈希与数据源审计信息；
- `strategy_signal=BLOCKED_FROZEN_V19_ENGINE_NOT_DEPLOYED`，禁止自动交易。

可直接在 ChatGPT 对话上传此 JSON；也可以在 Windows 安装 Google Drive 桌面版后，设置 `SOXS_CHATGPT_SYNC_DIR` 为**已存在的**本地同步文件夹，脚本会复制这一个无密钥 JSON 文件到同步目录。同步后仍需 ChatGPT 具备相应 Drive 连接与访问权限；本地文件并不会自动被 ChatGPT 读取。

## 验收标准

- 单元测试 `test_soxs_incremental.py`、`test_soxs_chatgpt_export.py` 通过；
- 采集步骤为 `ALPACA_COLLECTION_MODE INCREMENTAL` 或 `ALPACA_INCREMENTAL_UP_TO_DATE`（首次为 FULL）；
- `alpaca_audit.json`、`soxs_forward_audit.json`、`soxs_monitor_indicators.json`、`soxs_chatgpt_snapshot.json` 均为 PASS；
- `orders_enabled=false`，冻结 v1.9 引擎缺失时不输出可交易结论。

注意：新增脚本的提交不等于 Windows 实机验收。需要使用最新 commit 重新执行工作流或本地脚本，确认四份审计全部 PASS。
