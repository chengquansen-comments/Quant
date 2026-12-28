# JYP06 与 Z3 并列正式检阅

2026-12-28 用户直接指定 `Z8.JYP06@0.1.0`。与 `Z3.73-20@0.1.0` 同为 `USER_DESIGNATED_OFFICIAL_READ_ONLY`。两个版本独立评估相同的统一账户，不能将两份资产目标叠加、预分本金或合并委托。未指定版本的组合检阅仍使用 J01。原 Z3 时钟、V18 和影子报价、JYP01 研究观察以及 JF01 前瞻不变。本次不启用 SaaS 交易实例、自动下单或定时任务。

## 入口

在 Quant 根目录使用原研究环境。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/Temp/quantsaas-z2-python-numpy126'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_jyp06_official verify
python -B -m tools.soxs_template.z8_jyp06_official pair
```

- `verify` 核对正式指针、原始协议、冻结实现、历史复算、并列索引和本版私有凭证链。先看 `state` 与 `complete`。首收盘前为 `waiting_first_close`。上游缺日或本版缺少输入时分别为 `upstream_missing` 与 `independent_inputs_missing`。
- `pair` 分别核对 Z3 和 JYP06，只有最新共同收盘同日齐备时才并列给出目标。缺口期间 `comparable=false`，不拿其他策略、历史目标或前瞻虚拟仓代填。单独查询 Z3 继续使用 `python -B -m tools.soxs_template.z3_decision_clock verify`。
- `targets` 在缺少本期独立记录时拒绝输出。首份收据无相邻上期目标，禁止据此补挂。输出是收盘检阅资料，不证明下单时已获额度或取得报价。
- `replay` 使用原 JYP06 引擎逐字段复核 14 条主压历史路径，不推进真实账户。禁止关闭 Python 断言。

## 冻结口径

JYP06 采用 JYP04 的 SV31 三分账（SOXX、SMH 短模块各 30%，SMH 方向 40%）、345 和 WXC15、195 和 JX109、1.075 倍双核基础申请、12 期连续均龄。压力加权均龄在 6 至 18 期平滑调整，最多折减 25%，日变化最多 12.5 点。三仓资金只计一次。保持 80% 加密新增审批与恢复期资金让位。V7 新增按 90% 预算限制，不强制连带卖出其他留存腿。恢复首次最多 6.25 点，随后 12.5 点。禁止换用 JYP10。预留线不保证避免极端缺口。

## 首次衔接和逐日输入

首个可用交易日为纽约 2026-12-28，北京时间 2026-12-29 05:00 两项截止完成。以后使用 `z3-after-crypto@1.0.0`。只接收纽约常规收盘与当日 UTC 20 时加密截点均已完成的共同交易日。收盘后小时观测不得另择买卖点。实际首挂和开盘余量必须另行核验。该入口无任何下单功能。

输入目录为 `data/local/soxs_template/private/jyp06/`，凭证在其 `official-v1/` 子目录。原始账户、持仓、交易和对账材料只留本机。使用已核对的实际账户快照，不能复用 J01 的目标或仓龄。账户快照结构与现有统一账户只读快照一致，必须含所有 13 个工具及普通和条件在途。不可识别仓位、第三仓在途新增或未解条件单须先核清。真实库存不能以拟成交卖出提前扣减。

JYP06 的独立输入包位于资金分配完成、仓龄和最后风险审批之前。前置组件需从本版同期信号和实际持仓重建。当前没有自动生产这份输入的服务。程序校验绑定、时钟和数值约束，并复算最后阶段，不能仅凭一个声明字段证明上游信号来源。无法取得核实材料时保留缺口。

| 字段 | 核验口径 |
|---|---|
| `strategy`、`cost`、`modules`、`assets` | 正式版本、main 及代码中 SLEEVES 和 ASSETS 的完整顺序 |
| `day`、`clock`、`decision_ms`、`source_end_ms` | 纽约交易日、正式时钟、共同决策毫秒时点和同一数据截止 |
| `upstream`、`parent` | Z3 当日时钟收据 SHA-256 及本版 verify 返回的上一收据摘要 |
| `stage` | 固定为 `post_allocation_pre_age`，前置 351、X109、修复让位和 1.075 已计入，禁止重复放大 |
| `pre_age_core`、`prior_core` | 已扣预留的仓龄前七腿账户权重、本版上一期七腿原义务，SOXS 为负。在途另计 |
| `third`、`reserve`、`third_limit` | 第三仓六腿的核准申请权重、账户预留比例和当日原核准名义上限。实占本金与名义分开校验 |
| `snapshot`、`snapshot_sha256` | 本机私有目录下的新鲜快照及原字节摘要，收盘后采集，核验时不超过 15 分钟 |
| `inventory_age`、`inventory_asof`、`reconciled` | 七腿实际剩余数量的数量加权共同期仓龄、与快照 end 一致的毫秒时间、逐笔和在途核查完成标志 |
| `initial_state` | 仅首期，必须有本版前一共同日的独立衔接依据。提供 day、strategy、verified 与 state，含 hair、sign、age_cut、deferred、up。后续从凭证链恢复，禁止手填替换 |

七腿顺序为 BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY。第三仓信号按 LLY、GLD、SLV、BNO、SPCX、ANT，执行工具为 LLY、XAU、XAG、BZ、SPCX、ANT 对应合约，核实价格、单位和合约身份后才可用于检阅。

```powershell
python -B -m tools.soxs_template.z8_jyp06_official append <本版已核对的私有输入包>
python -B -m tools.soxs_template.z8_jyp06_official targets
```

只接受相邻日期。每份输入、审批和账户快照按哈希串联，重复日期、断链及历史漂移均停止。原研究使用 75,000 U 固定执行规模，计算器保留该参考档位，同时列示按实际统一权益计量的压力。出现 `review_pending` 即报告剩余风险。收盘检阅 `submission_approved=false`，不得外推为加密新增审批、挂单建议或委托授权。

## 证据边界

原历史截止 2026-12-10。86 条局部路径八块 PBO 为 70%，JYP06 前三正贡献占主压 61.85%／63.33%，独立前瞻不足，原回撤门槛未通过。加密减仓半量时 2021-11-09 决策压力曾为 100.49%。登记保留全部未通过项。登记文件不可覆盖，后续策略变更另行编号和确认。

