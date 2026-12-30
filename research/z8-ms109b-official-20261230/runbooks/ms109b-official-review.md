# MS109b 独立正式只读检阅

北京时间 2026 年 12 月 30 日，用户指定 `Z8.MS109b@0.1.0` 用于三仓只读检阅。以 `data/local/soxs_template/research_champions/active_ms109b.json`、`MS109b-v0.1.0.json` 和 `ms109b-v0.1.0/parity.json` 为准。仅在明确点名 MS109b 时使用。J01 默认、R 独立、JLR96 三仓基准和 JYP06 与 Z3 并列规则不变。无策略实例、自动调度、下单或撤单权限。

## 版本与证据

冻结输入来自 `z8-ms103-114_20261230` 的 13-tests、15-comparison 和 20-neighbor。主窗 2021-05-03 至 2026-12-10，1,409 个共同收益期，固定 75,000 U 执行。两档成本各七条路径复算通过，包含正常、延迟、阻塞、两种部分成交、剔除布油及独立 94 期原生合约模拟。用户指定的正式身份与量化验收分开。原生观察来自模拟，没有独立前瞻。原研究档案保持冻结。

| 层 | 采用的规则 |
|---|---|
| 加密 | no03B，同一规则处理已入篮的 ETH、SOL、HYPE，BTC 单列。底部额外恢复只留当期一档，不叠加额外上行倾斜。沿用 345 执行 |
| 半导体 | SV44-live，原 SOXX 和 SMH 两个短模块与 SMH 方向模块，plainStep 当期减速。按 SOXS、SOXL、SPY 有符号合计 |
| 第三仓 | 105 个共同期正收益最高者，按月复核。LLY、GLD、SLV、BNO 对应 LLYUSDT、XAUUSDT、XAGUSDT、BZUSDT。代理与交易标记价分开。只用已核准的可回收余额 |
| 组合 | 基础 1.075，63／252 双票分配增强，上限 15%。仓龄 6 至 18 期平滑扣减，最多 25%，单期最多 12.5 点。V7 原 95% 保护、首步 6.25 点、续步 12.5 点。加密与第三仓原 80% 闸门保留 |
| 共同审批 | 97.5% 压力许可，存量与新增同留缓冲。同向基础缺口优先，剩余同比例。V7 结转按仓龄前申请扣掉明确拒绝量，实持与在途取严。旧仓未退出的本金仍占用 |

主成本为指定检阅口径。纽约 2026-12-29 是本次首个核对日。按 `z3-after-crypto@1.0.0` 在美国实际常规收盘和 UTC 20:00 加密收盘都完成后决策。不得用小时行情生成买卖点。第三仓旧义务、真实库存、未成交买单和增强恢复均只算一次。

## 只读操作

在 Quant 根目录保留 Python 断言。以下步骤不会委托。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z3_execution_v18 verify
python -B -m tools.soxs_template.z8_ms109b_official verify
python -B -m tools.soxs_template.z8_ms109b_official signals
python -B -m tools.soxs_template.z8_ms109b_direction
python -B -m tools.soxs_template.z8_ms109b_official capture
python -B -m tools.soxs_template.z8_ms109b_age
python -B -m tools.soxs_template.z8_ms109b_inventory
```

- `verify` 校验登记、原始研究摘要、代码、两档复算、时钟和独立收据。不接受重复登记覆盖。需重做历史校验时运行同模块 `replay`。
- `signals` 从已完成的最新日线和市场快照核对本版加密原始请求、未预留前上界及第三仓月选。必须核对历史重叠 1,301 个共同收盘。当前冻结四标的月初价格表只覆盖至 2026 年 12 月，以后月份须按新的实际收盘资料延伸月选。方向核验只覆盖 SMH 方向，不能代替两本短模块。
- 上界按本币原始申请、实际可用上游系数、最多 1.075 倍基础和 1.15 倍增强计算，未扣第三仓、仓龄和后续风险审批。只用于判断超出范围的方向。不可把上界转成挂单。
- `capture` 仅用 GET 核对统一账户 actualEquity、普通及条件单、当前持仓、前一个共同收盘以来的委托及成交。账户与活动记录仅落在 `data/local/soxs_template/private/ms109b`。有在途、撤单、部分成交或数据缺口时单独逐单对账，核对已成额、余量和剩余名义，不得把未核实当零。`inventory` 只支持无当期活动的已核对分支，核对数量、成交、持仓加权年龄和存量压力。存量压力没有替代未核实的 V7 结转义务。

## 独立衔接

1. `complete=false` 时，分列可核实的账户事实、原始信号和缺少的凭证，不得借用其他策略的前日目标、从实仓倒算昨日目标或从模拟仓替代实盘。首次需要已核实的前一个共同收盘状态。若错过首期，不得伪填历史或直接跳期。
2. 完整的本机核对包须绑定 `parent`、`registration`、`upstream` 摘要、`strategy`、`modules`、`clock`、`day`、`decision_ms=source_end_ms`、`cost=main`。用登记里的模块序列、`allocation_windows=[63,252]` 和 `stage=post_allocation_pre_age`。首次的 `initial_state` 须有版本、相邻交易日与核验记录，包含 `age_cut`、`deferred`、`recovering` 和 `next_v7`。后续只接本版上一期。
3. 确认份额、增强、回收和三仓请求来自本版独立的日级上游。核对 `pre_age_core`、`boost`、`prior_core`、`inventory_age`、`third`、`third_limit`、`reserve`、`brake`、`assets`、`inventory_asof`。账户快照采集跨度至多一分钟，核对时距结束不足十五分钟。`snapshot`、`activity` 及各自 `snapshot_sha256`、`activity_hash` 绑定真实对账文件。只有实际核清后才能确认 `reconciled`、`allocation_verified` 和 `funding_state_verified`。
4. 完整核对后才执行同模块 `append <本地私有输入包>`，再运行 `targets`。只读程序从独立的仓龄前申请核算风险许可，不提供提交接口，任何委托另需授权。

## 风险和验证

常规分钟压力曾达到 100.57%／100.37%，加密成交半量时计入未平义务曾达到 101.05%／100.84%。冲击仅为给定假设下的资金缺口检验。前三正贡献约占 73.22%／79.25%，累计试验族 PBO 超标。不得删除失败证据、放宽安全约束或把研究晋升视为实盘上线。
