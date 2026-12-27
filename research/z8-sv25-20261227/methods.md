# 半导体仓精简实验 SV25–30 ｜ 研究协议和复现

[结论](README.md) · [全版本保留检验](screen.csv) · [结构对照](structure.csv) · [逐项指标](preservation.csv) · [文件指纹](manifest.json)

## 目标和比较方法

用户希望结构更简单，同时保住收益和回撤。研究比较两把尺。正式半导体为 `soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp`，原组合为 `Z8.J01-vote-style25@0.1.0`。较强研究对照为 `Z8.SV12-earthMetal@0.1.0` 和 `Z8.SV12-earthMetal-J01@0.1.0`。前期证据见 [SV12](../z8-sv07-20261227/README.md)、[SV24](../z8-sv24-20261227/README.md)。

- 本次自行冻结的严格判据为同窗终值不低且最大回撤不加深，独立仓与三仓、主成本与压力成本四种情况都要满足，浮点容差 10⁻⁹。另列近似保留，要求各自终值至少为相应基准的 99%，回撤增幅最多 0.25 个百分点。这是研究对照带宽，未获得用户同意的实盘风险预算。正式采用仍须独立验收。
- 复杂度拆分为独立持仓决策路径数、实际回放账户数、是否另需原 V7 影子、附加信号与外层档位，不合成单一分数。把同一个决策复制到两个资金槽不增加独立信号，但保留原分账、预留与调拨约束。未模拟合并实盘订单后的排队或冲击节省。
- 仓内做空反向工具 SOXS 和做多 SOXL 都产生半导体上涨方向风险。“短模块”指原 SOXS 做空模块。“方向模块”沿用原长模块代码，可以做空 SOXS、持有 SOXL、SPY 或现金。SOXX 与 SMH 是信号来源。单尺试验只改变所列仓内决策，外层仍用 SOXX，其他原始风险输入和历史报价模型没有删除。

## 版本表

下表每个名称前加 `Z8.`，后加 `@0.1.0`，三仓版本在 @ 前加 `-J01`。例如 SV28-longSMH 对应 `Z8.SV28-longSMH@0.1.0` 和 `Z8.SV28-longSMH-J01@0.1.0`。具体参数和成本均由各轮协议绑定。相同 ID 的复核沿用同一规则。

| 版本 | 具体结构 |
|---|---|
| SV25-exactV7、SV25-exact12 | 只计算 SOXX 与 SMH 两套短和两套方向路径。跳过两条不进入分配的 XSD 独立账户以及中间被替换的资金回放。直接计算选用的 attack_125，跳过其余 15 条方案。保留实际策略使用的所有原始信号 |
| SV26-local | 预定主版。土从原 V7 影子行业方向高于 2.5 倍改为本短模块名义占当时净权益超过 75%。金保持原双尺弱与 5 期下行占优 |
| SV26-fast、SV26-earth | 分别删除金的 21 期双弱条件、整个金的额外修正，均保留本腿土 |
| SV26-plain、SV26-bare | 只要属于可调整的原普通补空、部分天气回补，就做相同幅度修正。bare 另外去掉短期重复加倍 |
| SV26-uncapped、SV26-once、SV26-weather | 分别取消土的仓位触发门槛、取消同类重复信号加倍、去掉金的附加过滤。uncapped 仍保留硬上限 |
| SV26-q70、SV26-q80、SV26-small、SV26-large | 本腿门槛 70%、80%，或调整幅度乘 0.75、1.25 |
| SV27-shortSOXX、SV27-shortSMH、SV27-longSOXX、SV27-longSMH | 从原 V7 出发，对短或方向模块仅运行指定的一套决策，另一组保留双尺 |
| SV27-onlySOXX、SV27-onlySMH | 两组都仅运行所列一套信号，不加土金 |
| SV27-noAttack、SV27-noReversal、SV27-noExtension、SV27-noCut、SV27-flat、SV27-daily | 原 V7 依次删除 1.25 倍进攻、删除 2 倍反转、反转不再依 RSI 延长、删除日线减仓、资金请求固定为 1 倍、同档增配恢复每日判断。保护上限不变 |
| SV27-lean、SV27-three、SV27-two | fast 去反转续持、local 仅短模块用 SOXX、local 两组都用 SOXX |
| SV28-local、SV28-fast、SV28-solo | 观察单尺比较后追加。两组都用 SMH，分别结合 local、fast 和只按 SMH 五期判断金的 fast |
| SV28-noReversal、SV28-noExtension、SV28-once、SV28-plain、SV28-earth | 同一 SMH 结构下，依次删除 2 倍反转、删除反转续持、删除重复加倍、两修正免附加触发、仅本腿土 |
| SV28-shortSMH、SV28-longSMH、SV28-cross、SV28-soloSOXX | local 只合并短、只合并方向、SOXX 管短且 SMH 管方向，或把 solo 整体信号替换为 SOXX |
| SV28-q70、SV28-q80、SV28-small、SV28-large | SMH 两决策结构的本腿门槛或幅度邻域，同 SV26 |
| SV29-compact、SV29-plain、SV29-bare、SV29-opposite | 分别在 SV28-solo、SV28-plain、免重复加倍的 plain、SOXX 反向对照上再删 2 倍反转和 RSI 续持 |
| SV29-q70、SV29-q80、SV29-small、SV29-large | 对已见的 SV28-solo 保留版本号，再做四个本腿邻域 |
| SV30-cross50、SV30-long50 | 分别把 SV28-cross 和 SV28-longSMH 的 60/40 资金目标及归位判断改为 50/50，原归位带宽不动。另按原 ID 补验两者的执行风险 |

## 订单、时钟、成本

1. 先读上轮协议、校验文件指纹和登记。原 V7 的 2,499 个收盘自 2017-01-03 初始化。独立仓早段从 2019-09-03 起至 2021-10-06。主比较从 2021-10-06 至 2026-12-10 共 1,300 个共同收益间隔，按 2025-09-05 划分 HYPE 入篮早晚。94 期原生合约另算，起于 2026-07-29。合并信号和等分资金从初始日起按新结构运行，按相同锚点重新归一，不假设中途无成本迁仓。土金及外层删档从主窗起生效，早段仅诊断路径结构，不是整套最终规则的新样本。
2. SV25 逐日比 V7 与 SV12 两个原版，要求完整内部账本、持仓标记、订单及资金计划逐项序列化指纹相同，另比较逐日净值、敞口、费用和换手数组。三仓对相同输入复用同一路径，重验组合与封存对照。跳过 XSD 的账户计算不意味着 XSD 的所有市场数据都可从系统删去。
3. 原许可只在 SOXX 多头、方向模块均为 NORMAL 或 ATTACK、短模块均允许且无风险警报、无待减、总名义至少 0.90 时请求 1.25 倍，默认 1 倍，再受低位反转和日线减仓覆盖。只取已完成收盘的许可，禁用事后开盘结果。每日信号决定下一窗口，保留周首普通增配、原限价成交、部分成交及余单优先、共同归位和原 2 个百分点外层微调规则。分钟只模拟执行。
4. 土在原补空上减量，实际回补后的首次恢复豁免。金只对原部分天气回补加量，不超过剩余股数。每步以原申请 10% 和现有股数 2.5% 较小者起，5 期内同类重复调整乘二，除非版本明确取消。原硬保护、退出和未清旧单不改。本腿比例为实际持有股数绝对值乘标记价除以模块净权益。SOXX 主成本 78 个普通补空日，超过 70%、75%、80% 依次为 59、48、32 日，按 21 期间隔去重 22、21、16 组。SMH 同口径为 69、56、39 日，去重 25、24、19 组。2 倍档只有 3 组 13 个收盘，不依它选精细阈值。
5. 独立仓单位资金，主 / 压交易费 10 / 30 基点，外层调资 20 / 40 基点，年借款 5% / 10%，开盘及调资后名义上限 170%。10 万 U 三仓连续复利，另列 7.5 万 U 归位及原生合约。沿用加密 345、第三仓 195、351 分配，主 / 压费率 10 / 30 基点，参与率 1% / 0.5%。锁定上游双核份额、保护比例、原 96 / 90 个调资时点，复算半导体存量和净收益、三仓调拨、资金费及风险约束。历史代理与真实合约模拟分列，未重训上游，未合并实单。
6. lag、lag2 让追加判断输入滞后 1、2 个收盘，delay 将额外修正推迟一个决策并须有同类原单，half 减半补空申请，partial、stale 将指定补空与天气回补首窗成交减半或清零。用同场景主轮 SV12 对照。单尺替换仅替换附加金信号，整体路径替换另列。保留旧仓受阻、成交薄、调拨和重叠压力。

## 计量与稳健性

- 终值比为候选和基准的净值增长倍数之比减一。年化按实际年数，最大回撤、次数、深水日数和最长水下期按日历净值，Calmar 使用共同收盘。尾损为最差 5% 区间平均损失，组合换手为原口径加 V7 目标变化差。三仓简单贡献按 ln(1+组合收益)/组合收益 缩放后可加，零收益时取 1。按每个子仓较小平均名义配平只作事后归因。切勿把等名义视作可成交路径。
- [screen.csv](screen.csv) 包含对 V7/J01 和对 SV12 的两套结果，relative 为相对终值差，dd_delta 为最大回撤变化。数值乘 100 得百分比或百分点，正的 dd_delta 表示回撤加深。independent 为独立仓，normal 为三仓 10 万 U 连续复利。strict 和 near 为四种情况的交集。单笔真实报价及成交能力没有独立前瞻验证。
- 13 个连续段沿用此前边界。正段增量按净对数财富计算，最大及前三份额的分母为所有正贡献之和，有效正段数为其份额平方和的倒数。ex1、ex3 为算术扣除，逐段切回另见各轮 omissions.csv。约束包括 6/8 块 PBO 取较差值不超过 20%，调整 DSR 至少 95%，126/252 期不重叠首尾 Calmar 胜率至少 60%，最大及前三段不超过 30% 和 60%，邻域通过至少 70%。另检查去最好段、执行延迟、平均名义配平、逐年、扩展及滚动重选。历史总试验族仍不完整。
- SV26-local 是主轮预定挑战者。SV28-local 与复核的 SV28-solo 分别按追加轮协议与同结构 SV27-onlySMH 作增量检验，避免把仓内信号来源和土金调整混为同一效应。三轮从 631 期起每隔 126 期重选，训练使用扩展或最近 504 期，以两档较低 Calmar 排序。切换只限相容的内部维护规则，非相容的结构作独立对照。合并版本不能用中途瞬间换仓的方式撤回整套结构。SV28-longSMH 和 cross 是看到数据后的次级诊断，追加压力未构成二者完整的独立抗过拟合验收。SV30 等分是单一消融。
- 各级明细中的相对收益分母依其协议。主轮与 SV30 对 SV12，SV28 和 SV29 明细对 SV27-onlySMH。跨轮裁决请用[统一分母指标](preservation.csv)和[同压力对照](stress.csv)。重复版本一律按日路径交叉比对。
- 首次独立运行已完成 62 条正常回放，滚动重选时在全部版本中查找只为可切换子集计算的排名，导致排序中断。保留[原协议](inside/protocol.json)和[失败记录](inside/failed_run.json)。[修复入口](trial25_r2.py)仅在预定可切换子集内排序，核对后沿用全部正常路径，不改交易参数。SV25 的两种等价实现不作为新的经济观察重复进入排名。

## 证据和复现

| 研究环节 | 协议、结果和代码 |
|---|---|
| 原策略与精简 | [预筛查](support.py) · [精简代码](lean.py) · [原入口](trial25.py) · [排序修正](lean_r2.py) · [逐日等价指纹](equality.csv) |
| SV25–27 独立仓 | [协议](inside-r2/protocol.json) · [指标](inside-r2/metrics.csv) · [路径](inside-r2/paths.npz) · [索引](inside-r2/index.json) · [封存](inside-r2/results.json) |
| SV25–27 三仓 | [传导](carry25.py) · [协议](portfolio/protocol.json) · [指标](portfolio/metrics.csv) · [路径](portfolio/paths.npz) · [索引](portfolio/index.json) · [封存](portfolio/results.json) · [门槛](portfolio/rb_gates.csv) |
| SV28 独立仓 | [试验](alt28.py) · [协议](follow/protocol.json) · [指标](follow/metrics.csv) · [路径](follow/paths.npz) · [索引](follow/index.json) · [封存](follow/results.json) |
| SV28 三仓 | [传导](carry28.py) · [协议](linked/protocol.json) · [指标](linked/metrics.csv) · [路径](linked/paths.npz) · [索引](linked/index.json) · [封存](linked/results.json) · [门槛](linked/rb_gates.csv) |
| SV29 独立仓 | [试验](alt29.py) · [协议](last/protocol.json) · [指标](last/metrics.csv) · [路径](last/paths.npz) · [索引](last/index.json) · [封存](last/results.json) |
| SV29 三仓 | [传导](carry29.py) · [协议](last-linked/protocol.json) · [指标](last-linked/metrics.csv) · [路径](last-linked/paths.npz) · [索引](last-linked/index.json) · [封存](last-linked/results.json) · [门槛](last-linked/rb_gates.csv) |
| SV30 独立仓 | [验证](check30.py) · [协议](check/protocol.json) · [指标](check/metrics.csv) · [路径](check/paths.npz) · [索引](check/index.json) · [封存](check/results.json) |
| SV30 三仓 | [传导](carry30.py) · [协议](check-linked/protocol.json) · [指标](check-linked/metrics.csv) · [路径](check-linked/paths.npz) · [索引](check-linked/index.json) · [封存](check-linked/results.json) |
| 汇总复核 | [计量](lens25.py) · [横向对比](compare25.py) · [校验程序](verify.py) · [报告绑定](catalog/binding.json) · [主要下跌期及仓别贡献](components.csv) |

下载本目录并保留 Git 原始字节，在该目录使用 Python 3.10+ 和 NumPy 1.26 运行 `python -B verify.py`。校验文件、协议及证据指纹，从逐日路径重算主要指标、共同窗口、早段、年度、同名义和跨轮对照，复核资金保护、目标与组合贡献。压力冲击、分钟成交和全部多重试验仍需原 Quant 工作区的冻结引擎、数据和上游归档。

研究工具位于 `research/z8-sv25-20261227`，本地实验落在 `data/local/soxs_template/research/z8-sv25_20261227`。从 Quant 根目录依次用 `python -B` 执行对应研究路径下 trial25_r2.py、seal25.py、carry25.py、final25.py，再按 alt28.py、seal28.py、carry28.py、final28.py 执行追加轮，29 同序，最后 check30.py、carry30.py、final30.py、compare25.py 和 verify.py。保留原初次路径缓存及中止记录。路径编号取 index.json 的 i 加下划线，独立 x 列为净值、开盘调资前权益、收盘名义、开盘名义、调资后名义、调拨费、借款、单位数、收盘倍率。exposure 为 SOXS、SOXL、SPY，三仓的 nav、cal 为共同日及日历净值，legs、gross 按加密、半导体、第三仓排列。所有数据为研究模拟，不包含实盘对账。
