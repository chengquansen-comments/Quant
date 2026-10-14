# Bit浪浪｜Windows 自托管 Runner 每日 OKX 日线采集验收 v1.0

**状态：配置已修复并提交；尚未通过实际 Windows 日线采集验收。**

## 运行约束

- 唯一 Bit浪浪自动采集作业：`.github/workflows/bitlanglang-okx-shadow.yml`，每 UTC 00:13 一次，仅已收盘 UTC 日线。
- Runner：`[self-hosted, Windows, X64]`，使用 Windows 本地 Git、Python 3.11+ 及 PowerShell。
- 不恢复已暂停的 5 分钟轮询、旧版 Binance 模拟盘、高频 CI、历史回测的自动触发。
- 日线过程按原始 MD 对市场四季、原始前十、持续观察池、三项日线硬门槛及三买点研究状态做只读筛选；**每日日线任务的 5m Trade/Mark 请求数必须为 0，所有交易入口保持关闭。**

## 2026-10-14 发现的 Windows 自托管环境阻塞

1. [SOXS Windows 自托管运行 38528724733](https://github.com/chengquansen-comments/Quant/actions/runs/38528724733) 的 `Set up job` 阶段失败：下载 `actions/upload-artifact` 的 `codeload.github.com` 压缩包连续三次触发 SSL 连接错误。说明 Runner 已领取作业，但外部 GitHub Action 下载不能依赖当前网络。
2. [Bit浪浪 Windows 一次性探针 38530103950](https://github.com/chengquansen-comments/Quant/actions/runs/38530103950) 不包含任何 `uses`，`Set up job` 通过，但运行 PowerShell 脚本时收到 `PSSecurityException: running scripts is disabled on this system`。
3. 因此现有每日工作流已经改为不再使用 `actions/checkout`、`setup-python`、`upload-artifact` 等 Marketplace Actions。通过原生 `git init/fetch` 取得当前 `GITHUB_SHA` 的**确切版本**，用本地 Python 验证与采集，并经原生 Git 发布到隔离观察分支。GitHub 访问令牌只通过进程级 `GIT_CONFIG_*` 传给 Git，不写入仓库远程 URL 或持久 Git 配置。
4. 每一步调用的 PowerShell 显式使用 `-NoProfile -NonInteractive -ExecutionPolicy Bypass` **仅限该进程**。不改变机器级或组策略；如果组织组策略强制阻止执行，必须由 Runner 管理员调整允许的运行方式，而非绕过管理策略。
5. 修复后的轻量 [一次性探针 38530334522](https://github.com/chengquansen-comments/Quant/actions/runs/38530334522) 已提交，但在最后一次检查时仍处于排队；同期 [SOXS 38530137798](https://github.com/chengquansen-comments/Quant/actions/runs/38530137798) 正占用 Windows Runner 的 Checkout 步骤。探针文件随后已从默认分支删除，以免长期留下额外自动触发入口；既有排队运行仍可用于诊断。

## 必须满足的验收证据

工作流结束为 `success`，且已发布的 `bitlanglang-okx-shadow-observer/okx_shadow.json` 具有：

- `status=OKX_SHADOW_RESEARCH_ONLY`，`native_data.date_utc` 等于运行时前一个**完整 UTC 日**。
- `native_data.top10` 正好 10 项，无替代原榜或未来数据混入。
- `daily_snapshot_5m_market_api_requests=0`、`five_minute_fetch_started=false`。
- `permitted_real_order=false`、`binance_paper_ledger_touched=false`。
- `by_day/YYYY-MM-DD/okx_shadow.json` 与 `okx_shadow.md` 已写到隔离历史分支。采集失败时不能覆盖此前已确认的日报。

## 仍需核对

- Windows 本地 `git` 能否与 GitHub 私有仓库完成经过令牌认证的 TLS Fetch/Push。
- Windows 是否能找到 Python 3.11+，以及本机是否可以直接访问 OKX 日线公开接口。
- 临时 PowerShell 进程执行策略是否能实际运行脚本。
- Runner 是否长期在线，及是否被其他长时间 SOXS 作业占满造成排队。

这些证据**未通过之前不宣称 Windows 日线采集已恢复**。如需要一次性手动验收，使用 GitHub Actions 中的 [Bitlanglang OKX Daily Altcoin Screen](https://github.com/chengquansen-comments/Quant/actions/workflows/bitlanglang-okx-shadow.yml) 的 `Run workflow`；不会因此开启5分钟轮询或交易。
