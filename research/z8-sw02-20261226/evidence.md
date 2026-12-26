# 冻结、实现与复核

[研究结论](README.md) · [离线交互看板](catalog/SW02-SW03.html) · [交付哈希](manifest.json) · [前一轮 SW01](../z8-sw01-20261226/README.md) · [J01 规则](../z8-j01-20261225/J01-guide.md)

## 证据顺序

1. 本工作区的《系统总体拓扑结构》6.2、《策略数学引擎》组合风险贡献与资本守恒、J01 默认组合检阅、Z3 决策时钟、V7 降频修订和《进化计算引擎》z2-robustness@1.0.0 界定实现与验收。核对主登记及上游只读校验。正式版本由用户指定，原 126 期、前三贡献及大增量未通过项不变。
2. 依据 [SW01 固定提交](https://github.com/chengquansen-comments/Quant/blob/327cf611c36d08040a72b2fcb096f6586d59e8e8/research/z8-sw01-20261226/README.md) 及原有历史数据，先数资格、独立方向切换及分布，后冻结 [SW02 初次协议](interrupted/protocol.json)。不将年初至年末同一段趋势计作多次独立发现。六项前四种 21 期正向起段 67/68/71/62，反向 68/69/72/62，覆盖 2021–26。SPCX 仅 5/6，ANT 无。天然气从 4 月 2 日起 175 个收盘，21 期正向 101/154、转正 7 次，126 期仅 49 个全正样本。后两类证据稀疏。主成本核心正增量出现 912 天，合并相邻为 267 段，超过 2.5/5 点为 535/407 天。样本支持用于选择保守试探，未按盈利最优调阈值。
3. [SW02 初次中止记录](interrupted/failed_run.json) 保留现金对照第三仓冲击分支报错。另发现七资产原生盘口索引仍为六列、连续半卖可留下极小尾仓阻塞换仓。冻结 [SW02 修复协议](run02/protocol.json) 后按哈希复用不受影响的旧路径，改为现金跳过第三仓冲击、七列同步、首次半卖后连续下一次减持可卖余量。普通单边买入仍按原预算。主模型与选型参数不变。
4. 在观察 SW02 后才冻结 [SW03 初版](initial03/protocol.json)。复核发现初版以 195 当日目标为零代替月首选排除，在主、压复利中均于 2023-09-14、2024-02-22 和 2024-06-25 允许对被限制的 LLY 同名试仓。主 / 压还有 83 / 80 次新增请求共同分摊了 195 本可占用的增持步长。保留[初版结果](initial03/results.json)与[初版净值指标](initial03/metrics.csv)，不把它作为合规候选。冻结 [SW03 0.1.1](run03/protocol.json) 后按当月 126 期正分第一排除同名，逐日先为 195 预留足额新增步长。重新计算受影响路径。无试验的 recall 子项复用同一 ID。旧版本保留在搜索族及历史选型诊断中，绝不纳入执行建议。
5. SW02 结果含 182 路，SW03 初版 198 路，修正版 212 路，也复用已完成的控制与原试验。三个目录均包含继承路径，不能相加视为独立回测。每个 index.json 记录场景、版本与切换计划。独立前瞻为零。新观察无法冲销先前失败。

## 指标与边界

- 主账为 10 万 U 连续复利。另按 75,000 U 每个共同收盘外部归位并保留库存，指数逐期复合，94 期原生重叠也用该归位方式。复合账户与固定规模不混排。净年化按终初比的 365.25/日历天数次方减一。最大回撤和水下天数取每日净值，严格超过 15% 和 20% 的独立回撤按前高至收复只计一次。Calmar 分母取共同收盘回撤，另列日历口径。尾损按最差向上取整 5% 共同期的负平均收益。上涨捕获为 J01 正收益期间候选收益和除以 J01 同期收益和。Sharpe、Sortino 使用共同期间均值和样本标准差、负部均方根，年化按 √252。
- 每期现金净损益除当期期初权益得到分仓贡献 rᵢ，三仓和为 r。metrics 的 crypto、v7、third、gas、手续费和调拨费均逐期简单相加，不是复合回报。gas 含在 third 内。完整账本调拨费归第三仓，含 V7 因 351 倍率改变产生的调资成本，故取消第三仓仍有这一列，不能再扣一次。原生 V7 直接成交，无该代理调拨费。core_funding 为带符号资金费现金流，原生第三仓资金费已进损益。compare 用 Σrᵢ×log(1+r)/r 做可加对数归因，r=0 时乘数取 1。配对同预留固定 R 与 351 申请，执行和压力按各自权益复算。固定及原生现金配对逐日核验核心目标、持有和损益，复利账不强制相等。
- 令 w 是各路径对当期期初权益的有符号名义权重。恢复样本由未扣预留的 dyn25 加密或 V7 各自绝对名义之和较前一期上升超过 1e−10 决定。双升另列。对每条腿取归还版目标方向 s、绝对目标 T 和提交前同向持有 H。D=(T−H)⁺，只纳入分仓合计 D>1e−10 的日期。长窗 V7 的 H 用上一期目标，原生及加密用提交前实物模拟（含既往迟到成交）。每方案同向量 A=max(s×w,0)，依次用当期目标与期末数量按信号锚价计的库存。缺口率=Σmin[D,(T−A)⁺]/ΣD。两种缺口不可相加。逐日缺口相对基准增逾 1e−8 权益算一次恶化。长窗 V7 的 actual_gap 是目标代理。提交前状态和归还版需求只供后验检验。分母未扣同向已有承诺的真实账户义务，无法推断实盘缺钱或资金到账小时数。
- 期末核心压力为 −w·s+1.05×冲击后按档维持保证金/期初权益。四币 −40%、SOXS +45%、SOXL −45%、SPY −15%。85% 为参考线。第三仓、未知在途和实际抵押品未完整覆盖。成交比例按完整委托窗口的信号锚价名义，原生第三仓依原生开盘计。时钟延迟、减仓半成、轮换卖出受阻、成交量参与减半和多穿价 5 基点沿用原引擎。第三仓半卖为连续卖出交替半额与可补余量。重叠情景中只要有同日买卖意向就阻断旧卖，新增只用尚未占用的增量。并非每个意向都有买入成交，是复合压力情景。
- 9 项首轮族及后续累计族用双成本较低 Calmar 选择。共用 z2_robustness 做 6/8 块 PBO、DSR（含历史至少 2,808 次加本族的敏感性）、126/252 收益非重叠头尾窗口、冻结 13 段正负贡献、邻域、延迟和跨段检验。按每个事件、每年与双成本各自前三正段切回 J01 重跑，切回保留库存。逐腿及整体替换前四项为 XLV、IAU、SIVR、USO 仅检验代理依赖。第 631 个索引起每 126 期按已走完历史重选，训练从 126 起，隔一期，另用 504 滚窗。两侧每仓收益贡献各缩至较低平均名义的匹配仅作事后归因。原完整搜索族不齐，局部检验与全历史判据分别列示。无保险豁免，无自动晋升。

## 文件与复现

|证据|SW02|SW03 初版|SW03 修正版|
|---|---|---|---|
|冻结参数、版本与数据哈希|[protocol.json](run02/protocol.json)|[protocol.json](initial03/protocol.json)|[protocol.json](run03/protocol.json)|
|封存结果与逐项哈希|[results.json](run02/results.json)|[results.json](initial03/results.json)|[results.json](run03/results.json)|
|重放编号和切换日程|[index.json](run02/index.json)|[index.json](initial03/index.json)|[index.json](run03/index.json)|
|每日归一贡献、核心目标及净值|[paths.npz](run02/paths.npz)|[paths.npz](initial03/paths.npz)|[paths.npz](run03/paths.npz)|
|全窗净值、风险、资金费、成交|[metrics.csv](run02/metrics.csv)|[metrics.csv](initial03/metrics.csv)|[metrics.csv](run03/metrics.csv)|
|逐年与 HYPE 前后|[periods.csv](run02/periods.csv)|[periods.csv](initial03/periods.csv)|[periods.csv](run03/periods.csv)|
|各对照整账净增量和成本差|[compare.csv](run02/compare.csv)|[compare.csv](initial03/compare.csv)|[compare.csv](run03/compare.csv)|
|各核心恢复缺口、恶化天数|[recovery.csv](run02/recovery.csv)|[recovery.csv](initial03/recovery.csv)|[recovery.csv](run03/recovery.csv)|
|主要版本逐日恢复对照|[episodes.csv](run02/episodes.csv)|[episodes.csv](initial03/episodes.csv)|[episodes.csv](run03/episodes.csv)|
|第三仓各资产实际参与及净贡献|[assets.csv](run02/assets.csv)|[assets.csv](initial03/assets.csv)|[assets.csv](run03/assets.csv)|
|21 期候选的同名目标与持有（含 195 同名，不能全作新试验）|[nursery.csv](run02/nursery.csv)|[nursery.csv](initial03/nursery.csv)|[nursery.csv](run03/nursery.csv)|
|本轮族净值统计|[rb_family.csv](run02/rb_family.csv)|[rb_family.csv](initial03/rb_family.csv)|[rb_family.csv](run03/rb_family.csv)|
|PBO 与平局|[rb_pbo.csv](run02/rb_pbo.csv)|[rb_pbo.csv](initial03/rb_pbo.csv)|[rb_pbo.csv](run03/rb_pbo.csv)|
|各组合训练、验证排名|[rb_splits.csv](run02/rb_splits.csv)|[rb_splits.csv](initial03/rb_splits.csv)|[rb_splits.csv](run03/rb_splits.csv)|
|DSR、自相关与累计搜索敏感性|[rb_dsr.csv](run02/rb_dsr.csv)|[rb_dsr.csv](initial03/rb_dsr.csv)|[rb_dsr.csv](run03/rb_dsr.csv)|
|邻域|[rb_neighbors.csv](run02/rb_neighbors.csv)|[rb_neighbors.csv](initial03/rb_neighbors.csv)|[rb_neighbors.csv](run03/rb_neighbors.csv)|
|主窗、延迟、时序外推|[rb_compare.csv](run02/rb_compare.csv)|[rb_compare.csv](initial03/rb_compare.csv)|[rb_compare.csv](run03/rb_compare.csv)|
|同仓敞口匹配|[rb_matched.csv](run02/rb_matched.csv)|[rb_matched.csv](initial03/rb_matched.csv)|[rb_matched.csv](run03/rb_matched.csv)|
|首尾非重叠胜率|[rb_windows.csv](run02/rb_windows.csv)|[rb_windows.csv](initial03/rb_windows.csv)|[rb_windows.csv](run03/rb_windows.csv)|
|逐窗明细|[rb_periods.csv](run02/rb_periods.csv)|[rb_periods.csv](initial03/rb_periods.csv)|[rb_periods.csv](run03/rb_periods.csv)|
|正贡献集中度与负贡献|[rb_concentration.csv](run02/rb_concentration.csv)|[rb_concentration.csv](initial03/rb_concentration.csv)|[rb_concentration.csv](run03/rb_concentration.csv)|
|逐事件撤回|[rb_events.csv](run02/rb_events.csv)|[rb_events.csv](initial03/rb_events.csv)|[rb_events.csv](run03/rb_events.csv)|
|时序重选记录|[rb_folds.csv](run02/rb_folds.csv)|[rb_folds.csv](initial03/rb_folds.csv)|[rb_folds.csv](run03/rb_folds.csv)|
|逐项验收|[rb_gates.csv](run02/rb_gates.csv)|[rb_gates.csv](initial03/rb_gates.csv)|[rb_gates.csv](run03/rb_gates.csv)|

**独立复核。** 用 Git 原始字节保留本目录树，避免换行转换。只需 Python 与 NumPy。运行 `python -B verify.py` ，检查协议、结果及清单哈希，从 paths.npz 重算收益、缺口、资产、配对和分段表，逐格核对，另核验撤回前原事件贡献、126/252 胜率和固定规模核心一致性。分档压力、PBO、DSR、重选重放等保留上游封存值和哈希，这些项的全量重算另需原工作区。运行 `python -B final_board.py` 可离线重建看板。交付包含 [复核程序](verify.py)、[计量公式](measure.py)、[审计程序](robust.py)、[渲染基础](render.py)、[初版渲染](board.py)、[最终看板渲染](final_board.py)、[看板绑定](catalog/SW02-SW03.binding.json) 及 [完整清单](manifest.json)。

**重放。** 原 Quant 工作区需要冻结行情缓存、上游代码和登记。首次试验源码 [strategy.py](strategy.py)、[study.py](study.py) 保留中止历史。实际成功的 SW02 入口为 [strategy_r2.py](strategy_r2.py)、[study_r2.py](study_r2.py)、[seal.py](seal.py)，原工作区有旧缓存时按已封存哈希校验后使用。SW03 初版为 [study03.py](study03.py)、[seal03.py](seal03.py)，修正版为 [fix03.py](fix03.py)、[seal_fix.py](seal_fix.py)。从原项目根使用 `python -B research/z8-sw02-20261226/文件名.py`。严禁拿不同参数的缓存覆盖既有证据。研究与目录记录分别写入 data/local/soxs_template 下的 research 和 backtest_catalog 同名子目录。公开目录映射为 run02、initial03、run03。没有上传账户与实际对账资料。

压缩包内日期及信号共用，索引 i 对应每日数组 i_nav、i_cal、i_legs、i_gross。共同期起始日与下一共同收盘一一配对。主场景另有 i_book（顺序为 R、两核心 351 申请、旧仓、目标、空间、被动预留、期末第三仓、净售、交易费、调拨费、V7/加密倍率、第三仓换手），i_target、i_start、i_marked 为七腿目标、提交前和期末数量按锚价归一，i_held 为期末标记权重，i_third 为七项第三仓的目标、期末持有及净贡献。提取和统计不改变正式策略、前瞻或交易权限。
