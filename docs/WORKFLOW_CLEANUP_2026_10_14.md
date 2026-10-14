# Quant GitHub Actions 工作流第二轮清理记录（2026-10-14）

## 执行范围

- 本轮清理前：工作流入口共 **19** 个（Bit浪浪旧版31个已在 `bitlanglang/WORKFLOW_CLEANUP_2026_10_14.md` 另行清理）。
- 本轮归档并从 `.github/workflows/` 移除 **9** 个已经完成的一次性恢复/验收或功能重复的旧入口。
- 本轮保留 **10** 个核心入口，原始YAML完整归档于 `docs/workflow_archive/2026-10-14/`，可随时逐个恢复。
- **没有删除 Python 策略源码、历史行情、回测成果、持仓或 GitHub Actions 历史运行记录；没有更改任何交易阈值，也没有开通自动下单。**

## 已归档的9个入口

| 旧工作流 | 归档原因 |
|---|---|
| `us-daily-market.yml` | 旧版美股日线采集，与 Phase3/Phase4 及独立SOXS监控重复；保留后两者作为系统主线 |
| `us-oneweek-threshold-pilot.yml` | 单周阈值实验已被12周隔离训练/验证/留出研究替代 |
| `us-phase2-universe.yml` | Phase2历史覆盖探针；已进入冻结资产池和Phase3分片处理阶段 |
| `us-phase4-sip-probe.yml` | 单次SIP调整口径探针，正式采集已有数据源校验 |
| `us-phase5-acceptance.yml` | 阶段性一次性验收，正式Phase4和研究测试保留验收约束 |
| `us-phase6-acceptance.yml` | 阶段性一次性前瞻锁定验收，前瞻结算代码留在Phase4 |
| `us-size-evidence-restore.yml` | 2026-10-12盘后市值快照恢复任务已完成，仅需留存原始证据 |
| `us-size-filter-recover.yml` | 已完成对原市值筛选证据的单次复核 |
| `us-threshold-stale-run-cleanup.yml` | 已使用过的特定旧Run取消任务，不应作为长期工作流 |

原版可在 `docs/workflow_archive/2026-10-14/<文件名>` 精确查看。恢复时仅把指定文件从归档目录复制回 `.github/workflows/` 并提交；不要批量恢复已废弃的定时工作流。

## 保留的10个核心入口

| 工作流 | 角色 | 当前触发模式 | Runner |
|---|---|---|---|
| `bitlanglang-okx-shadow.yml` | Bit浪浪完整UTC日K筛选、只读、零5分钟请求 | 每天1次 + 手动 | Windows自托管 |
| `soxs-windows-self-hosted.yml` | SOXS/QQQ观察数据采集与来源验证 | 手动 | Windows自托管 |
| `soxs-v129-forward-journal.yml` | SOXS未来信号前瞻证据日志 | 定时/手动/受限Push | Ubuntu托管 |
| `us-daily-tests.yml` | 十策略与SOXS数据源单测 | 代码Push/手动 | Ubuntu托管 |
| `us-phase3-history.yml` | 64分片历史增量补采 | 定时/手动/受限Push | Ubuntu托管 |
| `us-phase4-incremental.yml` | 十策略日筛选、10亿美元市值、日报和前瞻信号 | 定时/手动/Phase3接续 | Ubuntu托管 |
| `us-market-benchmark-walkforward-v3.yml` | 同期SPY/QQQ超额收益回测 | 手动/受限Push | Ubuntu托管 |
| `us-pit-market-cap-research.yml` | 历史市值时点核验准入 | 手动/受限Push | Ubuntu托管 |
| `us-threshold-stability-governor-v2.yml` | 策略阈值稳定性/影子挑战者治理 | 手动/回测接续/受限Push | Ubuntu托管 |
| `us-threshold-walkforward.yml` | 十策略12周滚动阈值回测 | 手动/受限Push | Ubuntu托管 |

## 生产与安全边界

**工作流清理不等于Windows迁移已经完成。** Windows自托管Runner已能接到任务，但部分PowerShell执行策略、Git/Action下载与SSL问题仍需单独验收；以上仍使用 `ubuntu-latest` 的核心工作流可能继续受GitHub托管Runner配额/账户问题影响。本轮不将Linux脚本直接强行切到Windows，避免静默损坏数据与日志。

**消除重复任务：** 不再运行Phase2每日历史探针、旧US Daily Market与Phase3/Phase4重复的日线采集、旧单周实验及单次恢复任务。

**后续优化建议：** 核心美股/前瞻工作流按Windows原生环境逐个迁移，先验证Shell、依赖、GitHub访问、密钥与日志，再逐步恢复自动日程。迁移前不要把GitHub托管Runner运行失败报告为策略信号为零。

**GitHub Actions历史：** 删除工作流文件不会删除已存在的失败邮件或历史Run，也不会取消已经启动的排队/运行任务；需要单独管理历史运行记录。

原清理的Bit浪浪31份旧工作流列表及恢复提交见 `bitlanglang/WORKFLOW_CLEANUP_2026_10_14.md`。
