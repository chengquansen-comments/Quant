# SV04–06 证据和复现

[研究结论](README.md) · [交互看板](catalog/SV04-06.html) · [看板绑定](catalog/SV04-06.binding.json) · [文件哈希](manifest.json) · [上一轮](../z8-sv01-20261227/README.md)

## 版本与边界

按 Quant 三份设计文档实施研究。《系统总体拓扑结构》约束日级驱动和执行边界，《策略数学引擎》定义 V7、低频维护、资本守恒、J01 及共同日时钟，《进化计算引擎》定义 z2-robustness@1.0.0。正式状态和委托权限未修改。已校验上轮 [SV01–03](https://github.com/chengquansen-comments/Quant/blob/41da93a1ce03ab0e771e8124e0d24c211dbc8afb/research/z8-sv01-20261227/README.md) 的 158、84、70 条档案。

- SV04@0.1.0 使用原 V7 的 2 条历史路径拆解风险，未试验真实期权。SV05 和 SV06 依次冻结，归档各 90 与 130 条模拟，包含重复基准、消融、分组撤回、扰动与时序重选，不能按 220 个独立策略计数。
- 独立母本为 `soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp`。主候选 `Z8.SV05-flow@0.1.0`。组合母本为 `Z8.J01-vote-style25@0.1.0`，主候选 `Z8.SV06-flow@0.1.0`。SV06 的同后缀使用 SV05 已经重放的底层结果，add 为后验关注的次要版本。
- 版本后缀 flow 为方向波动与均线共同约束，trim / add 单独缩减维护减仓 / 增仓，noise 只看偏差大小，trend、energy 各去一项条件，all 处理所有同档维护请求。fast / slow 为 16 / 26 日，tight / wide 为标准化偏差 1.5 / 2.5，light / more 为暂缓 15% / 35%；SOXX、SMH 单尺替换。所有具体参数、预热与版本见协议。普通维护单不含首次、换标、换档、退出、原余单和短腿防守或恢复。
- 事前原始样本主成本在标准化偏差 2 内与外的减仓日期为 74 / 32，加仓 28 / 48。同一日两尺可分属两侧。加上均线条件后剩 23 / 11 日，再加波动方向和路径重算后仍有变动。事件稀疏，保留失败；不将原 2017 年起全部日期当作候选的决策样本。独立早期检验从 2019-09-03 后预热开始，未跨接到主测的候选状态。
- 原 V7 主压内层交易费参数为单边 10 / 30 基点，外层调拨费为 20 / 40 基点，外部借款年利率 5% / 10%。原有收益含历史资金费、现金和交易成本。V7 独立仓按收盘计风险，长腿档位、空头信号、原始盘口和部分成交规则均沿用，开盘调资和调资后总名义上限为原 170%。年换手为各腿实际模拟成交和外层调资占当时权益的近似总和按年归一，未穿透所有内部转移。
- J01 主窗 10 万 U 连续复利，另列固定 7.5 万 U 逐期归位、库存和费用连续，原生合约 2026-07-29 至 12-10 的 94 期也按 7.5 万归位。主压 10 / 30 基点，加密历史成交参与率上限 1% / 0.5%。主窗沿用原日线时钟，早收市只取当时已完成加密信号，不回填 2026-12-24 新时钟。小时、分钟仅用于估值与成交。组合中保留 345、195、351 原规则。V7 长窗输入采用受保护的净收益和收盘目标，原生子窗用历史合约重算成交。组合换手只以原换手加上模拟目标周转变化近似调整，不作实际成交量；净损益使用已重算成本，未重扣代理费。
- SV06 先按原资金保护时刻和目标重建 V7 可投资部分与闲置现金，开盘前总名义由原账户单位数、开盘前后权益和调资费还原。按冻结原份额、1.05 倍及各工具历史保护比例替换三条半导体仓名义，用受保护净收益替换原半导体净贡献，再跑统一权益、旧库存、风险和第三仓分配。原未持有的工具禁止自行映射新增。初次核验把只延迟维护修正的基准对到了整体延迟，已保留[初次协议](interrupted/protocol.json)与[中止记录](interrupted/failed_run.json)。第二次冻结修正基准核对，复用相同协议和哈希核实的有效旧缓存，新原版路径从头复算。该层未重新优化上游风险分配，不能推断为可上线收益。
- 独立和组合主版本均按历史 13 段做真实订单重放撤回换回，年度与前三段分别保留。delay 对新增缩量意图额外延迟 1 个日级决策，次日没有同向合格原单则不触发。lag 滞后一天市场条件，half 令双方同档原请求最多提交一半，不是盘口成交概率。stuck、thin、cross5、overlap 分别核对核心轮换受阻、量减半、额外穿价 5 基点和第三仓换仓旧卖被阻断的组合传导，不能解释为 V7 单独的成交压力。独立 V7 从索引 631 起隔一期、每 126 期用已完成数据重选，扩展和 504 期滚动。组合忠实传导相同切换计划 schedule，portfolio_rank 是改按组合收益排序的观察结果，未按这张表另跑。等敞口仅为事后逐仓缩放归因。保留低收益和风险失败项。
- SV04 的每期给付 p=max(0,−分段收益−起赔线)。打平成本 c 满足 Σlog(1+原日净收益+p−c)=Σlog(1+原日净收益)。不含真实合约的权利金、执行摩擦、基差、展期和给付上限。分段结果分别估计，不能相加。
- 各窗年化用净值终初比按 365.25/自然日数次方减一。最大日历回撤按前高至收复计算，独立 V7 只用常规收盘，Calmar 统一除共同收盘最大回撤。Sharpe / Sortino 按 252 期，用样本标准差 / 负部均方根。尾损取最差向上整 5% 共同期平均损失。单期各仓净贡献乘 log(1+r)/r 分摊组合对数财富，零收益乘数取 1。权益 1 基点为 0.01%，终值差均按同成本成对计算。账户压力只含双核心与原分档维持保证金。净值倍率不能外推实际容量。重合任务和受限库存均会影响其他仓。

## 数据索引

**SV04**　[协议](gap/protocol.json) · [结果](gap/results.json) · [每日段落](gap/daily.csv) · [尾部](gap/tail.csv) · [打平成本](gap/payoff.csv) · [原始维护意图](gap/maintenance.csv)

**SV05**　[协议](single/protocol.json) · [结果](single/results.json) · [独立仓明细](single/metrics.csv) · [调整订单](single/sizes.csv) · [分段](single/breakdown.csv) · [重选](single/folds.csv) · [索引](single/index.json) · [路径包](single/paths.npz)

**SV06**　[协议](combo/protocol.json) · [结果](combo/results.json) · [三仓比较](combo/metrics.csv) · [资金保护日程](combo/clock.csv) · [分段](combo/periods.csv) · [每日归因](combo/daily.csv) · [集中度敏感性](combo/composition.csv) · [五行职责](combo/roles.csv) · [修复事件](combo/wood.csv) · [恢复](combo/recovery.csv) · [外部市场尺](combo/evaluation.npz) · [原重选日程](combo/schedule.csv) · [组合排名诊断](combo/portfolio_rank.csv) · [索引](combo/index.json) · [路径包](combo/paths.npz)

|审查|独立仓|完整组合|
|---|---|---|
|全族|[SV05](single/rb_family.csv)|[SV06](combo/rb_family.csv)|
|PBO|[SV05](single/rb_pbo.csv)|[SV06](combo/rb_pbo.csv)|
|切分与平局|[SV05](single/rb_splits.csv)|[SV06](combo/rb_splits.csv)|
|DSR|[SV05](single/rb_dsr.csv)|[SV06](combo/rb_dsr.csv)|
|窗口胜率|[SV05](single/rb_windows.csv)|[SV06](combo/rb_windows.csv)|
|窗口明细|[SV05](single/rb_periods.csv)|[SV06](combo/rb_periods.csv)|
|逐事件撤回|[SV05](single/rb_events.csv)|[SV06](combo/rb_events.csv)|
|集中度|[SV05](single/rb_concentration.csv)|[SV06](combo/rb_concentration.csv)|
|等名义归因|[SV05](single/rb_matched.csv)|[SV06](combo/rb_matched.csv)|
|邻域|[SV05](single/rb_neighbors.csv)|[SV06](combo/rb_neighbors.csv)|
|延迟与时序比较|[SV05](single/rb_compare.csv)|[SV06](combo/rb_compare.csv)|
|门槛及判定|[SV05](single/rb_gates.csv)|[SV06](combo/rb_gates.csv)|

[独立仓训练折](single/rb_folds.csv) · [目录一](catalog/gap.json) · [目录二](catalog/single.json) · [目录三](catalog/combo.json) · [交付清单](manifest.json)

## 如何复核

以 Git 原始字节保留目录结构，Python 3.10+ 与 NumPy。运行 `python -B verify.py` 可从归档路径重算主要表格，验证给付打平、三仓净值、资金保护和目标映射、回撤和窗口、看板与哈希。运行 `python -B board.py` 可生成单文件 HTML。全部回放还需原工作区的底层盘口、冻结源码、上游登记和模型缓存，不能只用发布包逐笔重建。原根目录依次运行下列脚本，使用 `python -B research/z8-sv04-20261227/文件名.py`。初版中止协议单列，勿用初版覆盖后续结果。

[基准](baseline.py) · [维护规则](inner.py) · [独立仓计量](measure_sv.py) · [独立封存](seal5.py) · [首次组合适配](bridge.py) · [修正重放](bridge_r2.py) · [组合指标](portfolio.py) · [五行](roles.py) · [组合封存](seal6.py) · [看板](board.py) · [复核](verify.py)

压缩包以每个 index.json 的 i 为编号，独立 x 依次为净值、开盘调资前权益、收盘名义比例、调资后开盘名义比例、内层开盘交易后名义比例、外层交易费、借款利息、外层单位和收盘倍率。exposure 为三合约收盘有符号名义比例，execution 含请求数、全成数、非零成交数、换手、成交费、成交笔数、长腿换手及长腿请求数。组合 nav、cal、legs、gross 为共同净值、日历净值、三仓贡献及各仓名义，target、held 为许可和期末实物模拟或长窗代理。没有发布任何真实账户对账记录。

