# Bit浪浪｜Binance HTTP 451 阻塞恢复作业单 v10.3

## 现状（已核对代码与持久账本）
- GitHub hosted runner 调用 Binance USD-M `/fapi/v1/time` 返回 HTTP 451。
- `bitlanglang-paper-state:state.json` 为 `HALTED`、无持仓、无完整 UTC 日线；账本已有两条审计事件。
- 不更换平台混拼数据、不用 VPN/代理绕开地区限制、不使用 Testnet 价格冒充实盘行情、不自动清空或恢复账本。
- `BITLANGLANG_PAPER_ENABLE` 默认为关闭；千万不要通过反复执行受限制的 GitHub runner 来伪造验收。

## 首选恢复方案：合法可访问 Binance Spot 和 USD-M 公共 API 的自有主机

1. 先确认主机所在地区、交易所服务条款和当地法律允许访问这三条官方公共接口。
2. 在 **该主机** 上克隆 Quant（不需要币安账户密钥）。运行：
   ```bash
   python3 bitlanglang/paper_preflight.py --output preflight.json
   ```
   必须全部成功（Spot `/api/v3/time`、USD-M `/fapi/v1/time`、USD-M `/fapi/v1/exchangeInfo`），输出 `ready_for_public_market_checks=true`。HTTP 451/403 只能判为不可用，不可自动改用第三方聚合报价。
3. 仓库权限与网络隔离评估完成后，在 GitHub 仓库的 **Settings → Actions → Runners → New self-hosted runner** 注册 Linux runner。优先专用、非公共 fork 可触发的隔离主机。不要将注册 Token、交易密钥或 SSH 凭证贴到聊天或提交到仓库。
4. 在 **Settings → Secrets and variables → Actions → Variables** 配置：
   - `BITLANGLANG_PAPER_RUNNER`：已上线的专用 runner 标签，例如 `bitlanglang-safe-runner`（务必与实际标签完全一致）。
   - `BITLANGLANG_PAPER_ENABLE`：先保持 `false`，恢复账本后才改为 `true`。
5. 在 Actions → **Bitlanglang C Best-Effort Paper Runner (NO ORDERS)** → Run workflow 先手动运行 `action=resume_flat`，并填写可审计原因（例：`Approved host, spot and USD-M public API preflight passed`）。恢复仅在账户空仓、停机原因符合外部数据源错误、历史观察池没有不可恢复缺口时允许。若拒绝恢复，**不要删状态文件**。
6. 然后手动运行一次 `action=once`；确认 `latest_completed_utc_day`、市场完整性、实际 5 分钟 candles、Mark、funding 的验收证据，无任何授权交易订单。
7. 连续多轮无 451、无 missing Mark、无 UTC 日线跨天缺口后，再将 `BITLANGLANG_PAPER_ENABLE=true`。GitHub cron 仍属尽力执行，可能晚于入场的 90 秒窗口，绝非低延迟定时保证。
8. 审计账本以 `bitlanglang-paper-state` 独立分支为准，`decision_report.md` 是已提交的层级解释日报；无完整快照必须标记 `NO TRADE`，不能把编译成功解释为行情成功。

## 强制验收关口
- [ ] Spot + USD-M 两个公共行情域名在目标主机上合法可用
- [ ] GitHub 自托管运行器 online，Actions 工作流能执行
- [ ] 已有 HALTED 账本按原流程人工审计恢复，保留历史日志
- [ ] 当日完整 UTC 逐币榜单 ≥10，不用滚动24h替代
- [ ] BTC与山寨市场广度证据具备，研究代理明确标注
- [ ] 三项龙头条件、三类日线买点、5m 确认、Mark 和资金费率审计通过
- [ ] 纸面状态连续持久化、5m 延误不得追溯入场、日报准时且不伪造
- [ ] 人工同意启动 cron 开关，仅模拟交易

## 环境能力边界
机器人不能替用户购买或登录云主机、接受交易所服务条款、安装和注册自托管 runner；未满足上述条件之前不应宣布生产验收完成。
