# Bit浪浪｜GitHub Actions 工作流清理记录（2026-10-14）

## 清理结论

从 `.github/workflows/` 清理 **31 个旧版 Bit浪浪 YAML**，保留 **1 个**生产日线筛选 YAML。清理只涉及工作流入口及本说明文档：**不删除交易系统 Python 源码、不更改交易策略、不删除行情存档、不修改 SOXS/美股工作流、不启用任何下单权限**。

| 类型 | 数量 |
|---|---:|
| 清理前 Bit浪浪工作流 | 32 |
| 删除旧版 Bit浪浪工作流 | 31 |
| 保留 Bit浪浪工作流 | 1 |

## 唯一保留

`.github/workflows/bitlanglang-okx-shadow.yml`

- 每日 UTC 00:13／北京时间 08:13，在 Windows 自托管 Runner `[self-hosted, Windows, X64]` 上运行。
- 只读采集 OKX 已收盘日线，筛选市场季节、涨幅原榜、观察池、三项日线硬门槛和三种买点的研究状态。
- 每日任务 **5分钟K线和Mark K线请求数必须为0**；无模拟/实际下单；Binance 模拟盘保持 HALTED。
- 只有离线测试、新鲜UTC完整日线、前十覆盖和NO TRADE检查都通过，才更新观察分支。

## 已删除的旧 workflow YAML

- `.github/workflows/bitlanglang-alpaca-crypto.yml`
- `.github/workflows/bitlanglang-altcoin-backtest.yml`
- `.github/workflows/bitlanglang-binance-archive.yml`
- `.github/workflows/bitlanglang-full-pit-audit.yml`
- `.github/workflows/bitlanglang-funding-archive.yml`
- `.github/workflows/bitlanglang-historical-backtest.yml`
- `.github/workflows/bitlanglang-historical-universe.yml`
- `.github/workflows/bitlanglang-market.yml`
- `.github/workflows/bitlanglang-okx-5m.yml`
- `.github/workflows/bitlanglang-okx-p4.yml`
- `.github/workflows/bitlanglang-p1-continuous.yml`
- `.github/workflows/bitlanglang-p1-full-history.yml`
- `.github/workflows/bitlanglang-p2-fixed-silo.yml`
- `.github/workflows/bitlanglang-p2-full-silo.yml`
- `.github/workflows/bitlanglang-p3-attribution.yml`
- `.github/workflows/bitlanglang-p4-pullback-events.yml`
- `.github/workflows/bitlanglang-p4b-execution-lock.yml`
- `.github/workflows/bitlanglang-p5-wave-structure.yml`
- `.github/workflows/bitlanglang-p6-blind-benchmark.yml`
- `.github/workflows/bitlanglang-p7-funding-risk.yml`
- `.github/workflows/bitlanglang-p8-funded-silo.yml`
- `.github/workflows/bitlanglang-p8b-settlement-sensitivity.yml`
- `.github/workflows/bitlanglang-p9-contract-risk.yml`
- `.github/workflows/bitlanglang-paper-ci.yml`
- `.github/workflows/bitlanglang-paper-live.yml`
- `.github/workflows/bitlanglang-pit-holdout-2026.yml`
- `.github/workflows/bitlanglang-pit-leaders-90d.yml`
- `.github/workflows/bitlanglang-pit-universe.yml`
- `.github/workflows/bitlanglang-spot-universe.yml`
- `.github/workflows/bitlanglang-universe-probe.yml`
- `.github/workflows/bitlanglang-venue-probe.yml`

## 恢复与限制

- **Git 历史可恢复：** 清理前最后一个包含上述全部 YAML 的 main 提交为 `a814f6f9c0324148c4bd78b7da39252cfe9be46d`。若未来明确决定恢复某个历史测试入口，可从该提交**单独恢复指定文件**，而不是恢复高频扫描的整组配置。
- 旧脚本继续位于 `bitlanglang/` 文件夹，可供后续有意识地离线使用；已删除的工作流不再支持从 Actions 列表中手动触发。
- 删除 YAML **不会删除 GitHub Actions 既有运行历史，也不会退还已经消耗的配额**；旧提交中已创建的排队或运行中任务也不一定会立刻取消。如需清除历史记录或终止旧排队任务，需另行使用 GitHub Actions 的取消/删除运行控制。
- 自托管 Windows Runner 的外部网络、运行状态仍需按 `WINDOWS_DAILY_OKX_RUNNER_ACCEPTANCE_V1.md` 实测；配置已提交不代表真实日线已更新。
- SOXS、美股等其他项目的工作流和各自的计费/排队策略本次**没有修改**。
