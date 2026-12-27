# 版本、计量和证据目录

[五行顺序与研究决定](README.md) · [交付清单](manifest.json) · [上轮基础账本](../z8-sv04-20261227/evidence.md)

## 检验顺序

项目的实现约束来自三份设计文档。《系统总体拓扑结构》区分 SaaS 决策与执行反馈，《策略数学引擎》规定 V7 降频、双核心和 J01 的统一资金与库存口径，《进化计算引擎》规定 z2-robustness@1.0.0。本次只做历史研究，不产生实盘委托或自动晋升。

独立基线 `soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp`，三仓基线 `Z8.J01-vote-style25@0.1.0`。独立版本以 @0.1.0 结尾，组合版本在 @ 前加 -J01。完整版本由下列名称和协议表中的参数确定。

|次序|单项|顺序累计|
|---|---|---|
|木|Z8.SV07-wood|Z8.SV07-wood|
|火|Z8.SV08-fire|Z8.SV08-throughFire|
|土|Z8.SV09-earth|Z8.SV09-throughEarth|
|金|Z8.SV10-metal|Z8.SV10-throughMetal|
|水|Z8.SV11-water|Z8.SV11-throughWater|
|另行简化|Z8.SV12-earthMetal|仅土金，观察前五项结果后冻结|

首轮基准回放因缺少 math 导入中止，[首轮协议](interrupted/protocol.json)与[中止记录](interrupted/failed_run.json)保留。仅修复依赖。第一批 22 个版本包括基准、五个单项、不同前缀、全开去一项、六个邻域和两条单尺替换。先跑木、火、土、金、水各项与前缀，其后复核去除项、邻域与压力。去水与截至金的前缀相同，不重复计票。SV12 的 29 个版本含第一批全部 22 个，另加土金及六个相邻配置。SV12 不得作为第一批的盲测。独立两次归档各 102、116 路，第二次含前次 44 条正常路径。组合 252 路，保留同一份三仓对照。多次归档不等于多份独立支持。

### 事前样本与许可

- 在归档订单样本中，木的短/长周期为 4/16、5/21、6/26 时分别 14、11、12 个候选日，21 日间隔去重后主值有 10 个。土按旧仓内方向倍数 2.25、2.50、2.75 时分别 33、27、14 日，主值去重 13 个。金两尺均弱且短期下行占优分别 40、32、27 日，主值去重 20 个。火的初筛使用先前 Z6 已分类订单样本，主值 9 日，去重 4 个。该样本遗漏部分普通长腿维护，完整 V7 状态机在原始资格处核到 20 日，仍按稀疏门槛处理。水沿用上轮 19 笔、10 日作为参考。未按收益优化阈值。
- 原始日线只取当时已完成收盘。等权行业日对数变化取 SOXX 和 SMH 的平均。上、下行分别对正部和负部求均方根，等价于平方和之差的符号。双强为两尺收盘分别高于其 21 期简单均线，双弱为均不高于。土的参考敞口来自相同成本的原 V7 影子收盘，只读 t 及以前。单尺替换改变市场观察输入，不更换可投资合约。实际交易同时保留原日线、周末决策时钟、限价、未成余单和状态转移。
- 独立账本由 2017-01-03 初始化，原订单、四腿、市场记录、2,499 个收盘净值均核验。主版从 2021-10-06 收盘生效。独立早期样本单独从 2019-09-03 以后预热，至 2021-10-06 截止，不当成新前瞻。主 / 压内层参数 10 / 30 基点，外层资金调拨 20 / 40 基点，借款 5% / 10%。保留外层开盘与调资后 170% 硬上限。独立仓年换手为原成交估算加外层调资，未穿透所有内部对抵。
- 组合复用 [SV06 已验证的资金时钟](../z8-sv04-20261227/combo/clock.csv)。主 / 压 96 / 90 次原保护调整，与同成本基准资金保护日、工具许可比例、双核份额同期配对，重算新 V7 受保护收益、库存与名义。原零许可不凭空开仓。保留 345、195、351、风险与调拨检查。J01 上游历史决策保持冻结，三仓执行按候选路径递推。此项属于有条件的组合回放，未对上游再训练。V7 长窗按净收益和目标传导，组合换手按原口径加目标周转变化代理。原生合约 94 期采用实际历史约束下的模拟成交。组合主压费用 10 / 30 基点，参与率 1% / 0.5%。旧历史时钟不回填 12 月 24 日以后规则；小时或分钟不能创设交易点。

### 指标含义和反证

年度复利按终初比的 365.25/天数次方减一。独立使用收盘回撤，三仓另列每日估值回撤；Calmar 取共同收盘。回撤次数以严格超过阈值的独立前高至收复阶段计，未恢复段保留。最差 5% 收益按向上取整计算。Sharpe 和 Sortino 用 252 期和样本标准差、负部均方根。组合各仓按当期净贡献乘 log(1+r)/r 连接对数收益，零收益时取 1。交易费用、调资、资金费已入账，不能重复扣除。

木记录行业 21/63 均线外尺修复后 5 期 V7 贡献，外尺第 21 期收盘高于起点才记成功；标签只供后验检验。谷后三期按共同的原受保护 V7 指数回撤达到 10% 后的谷底计算，按完整 3 期贡献简单和计。火的分母限原 V7 贡献为正日。土按三倍行业方向、平均总名义、同跌压力和水下负担评价。金使用下行尾损和深回撤。水报告交易成本与原生窗口 V7 按锚价名义加权的兑现比例；长窗没有同口径订单不填零。目标差异可能由权益和库存漂移产生，不能用作独立交易次数。组合压力为双核心历史冲击损失加 1.05 倍分档维持保证金，未覆盖真实全账户担保关系。

delay 为新增修正等一个决策日且只在仍有同类合资格请求时生效。若届时没有原单，增量常归零，不能把持平视为通过。lag 为市场状态滞后一日。half 为双方普通维护和补空仅发原申请一半，天气保护不减半，不等于真实订单半成交。加密参与减半、额外穿价、旧卖受阻、第三仓换仓受阻另列。三仓撤回最优事件与前三段使用独立 V7 预先冻结的 13 段反事实路径，复用时逐项检查基准，单独保留组合最大段；本轮两主版本在两种成本下组合与独立最大段相同。等名义只按每仓平均敞口缩放已实现贡献，是事后归因。上游实际切换日程与组合排名观察分列。独立和组合各自用双成本较低 Calmar 计算 6、8 块 PBO 和 DSR，完整历史族未齐；独立前瞻为零。

## 文件

[首次程序](five.py) · [独立重放](five_r2.py) · [土金重放](focus.py) · [组合重放](joint.py) · [独立封存](seal.py) · [组合封存](seal_combo.py) · [五行与顺序](analysis5.py) · [独立计量](measure_sv.py) · [组合计量](portfolio.py) · [验证](verify.py) · [绑定记录](catalog/binding.json)

|档案|五项独立|土金独立|三仓|
|---|---|---|---|
|protocol.json|[单仓](single/protocol.json)|[简化](focus/protocol.json)|[组合](combo/protocol.json)|
|results.json|[单仓](single/results.json)|[简化](focus/results.json)|[组合](combo/results.json)|
|index.json|[单仓](single/index.json)|[简化](focus/index.json)|[组合](combo/index.json)|
|paths.npz|[单仓](single/paths.npz)|[简化](focus/paths.npz)|[组合](combo/paths.npz)|
|metrics.csv|[单仓](single/metrics.csv)|[简化](focus/metrics.csv)|[组合](combo/metrics.csv)|

[单仓改量](single/sizes.csv) · [简化版改量](focus/sizes.csv) · [单仓分段](single/breakdown.csv) · [简化版分段](focus/breakdown.csv) · [单仓选择计划](single/folds.csv) · [简化选择计划](focus/folds.csv)

[顺序增量](combo/sequence.csv) · [职责](combo/roles.csv) · [每日三仓归因](combo/attribution.csv) · [净增量集中度](combo/composition.csv) · [每日持仓与损益差](combo/daily.csv) · [行业周期](combo/phases.csv) · [年份及前后段](combo/periods.csv) · [谷底恢复](combo/recoveries.csv) · [外部机会](combo/opportunities.csv) · [资金时钟](combo/clock.csv) · [事件输入](combo/events.npz)

|稳健性|五项独立|土金独立|五项组合|土金组合|
|---|---|---|---|---|
|试验族|[明细](single/rb_family.csv)|[明细](focus/rb_family.csv)|[明细](combo/all_rb_family.csv)|[明细](combo/em_rb_family.csv)|
|PBO|[明细](single/rb_pbo.csv)|[明细](focus/rb_pbo.csv)|[明细](combo/all_rb_pbo.csv)|[明细](combo/em_rb_pbo.csv)|
|切分与平局|[明细](single/rb_splits.csv)|[明细](focus/rb_splits.csv)|[明细](combo/all_rb_splits.csv)|[明细](combo/em_rb_splits.csv)|
|DSR|[明细](single/rb_dsr.csv)|[明细](focus/rb_dsr.csv)|[明细](combo/all_rb_dsr.csv)|[明细](combo/em_rb_dsr.csv)|
|窗口胜率|[明细](single/rb_windows.csv)|[明细](focus/rb_windows.csv)|[明细](combo/all_rb_windows.csv)|[明细](combo/em_rb_windows.csv)|
|窗口详情|[明细](single/rb_periods.csv)|[明细](focus/rb_periods.csv)|[明细](combo/all_rb_periods.csv)|[明细](combo/em_rb_periods.csv)|
|事件撤回|[明细](single/rb_events.csv)|[明细](focus/rb_events.csv)|[明细](combo/all_rb_events.csv)|[明细](combo/em_rb_events.csv)|
|贡献集中度|[明细](single/rb_concentration.csv)|[明细](focus/rb_concentration.csv)|[明细](combo/all_rb_concentration.csv)|[明细](combo/em_rb_concentration.csv)|
|同仓名义归因|[明细](single/rb_matched.csv)|[明细](focus/rb_matched.csv)|[明细](combo/all_rb_matched.csv)|[明细](combo/em_rb_matched.csv)|
|邻域|[明细](single/rb_neighbors.csv)|[明细](focus/rb_neighbors.csv)|[明细](combo/all_rb_neighbors.csv)|[明细](combo/em_rb_neighbors.csv)|
|主窗与延迟|[明细](single/rb_compare.csv)|[明细](focus/rb_compare.csv)|[明细](combo/all_rb_compare.csv)|[明细](combo/em_rb_compare.csv)|
|验收|[明细](single/rb_gates.csv)|[明细](focus/rb_gates.csv)|[明细](combo/all_rb_gates.csv)|[明细](combo/em_rb_gates.csv)|

[五项训练折](single/rb_folds.csv) · [土金训练折](focus/rb_folds.csv) · [五项传导日程](combo/all_schedule.csv) · [土金传导日程](combo/em_schedule.csv) · [五项组合另排](combo/all_portfolio_rank.csv) · [土金组合另排](combo/em_portfolio_rank.csv)

## 复核

保留本目录 Git 原始字节，使用 Python 3.10 及以上、NumPy，运行 `python -B verify.py`。逐文件校验哈希，从压缩路径重新推导主要指标、单项与累计差、五行、逐日风险敞口、原始保护时钟、三仓净贡献、逐段及窗口胜率。盘口模拟、冲击档位和全套多重试验审计还需原工作区冻结输入。独立路径 x 的列为净值、调资前权益、收盘总名义比例、开盘及调资后总名义比例、调拨费、借款、单位数、收盘倍率；exposure 对应 SOXS、SOXL、SPY。组合 nav、cal 为共同和日历净值，legs、gross 是仓别净贡献与名义，target 为有符号目标。每个路径的前缀由 index.json 界定。

原 Quant 根目录下的完整研究入口位于 research/z8-sv07-20261227。依次用 `python -B` 运行 five_r2.py、seal.py single、focus.py、seal.py focus、joint.py、seal_combo.py。需要保留原中止记录、前轮研究代码、源数据及逐项缓存哈希。研究归档位于 data/local/soxs_template/research/z8-sv07-11_20261227 下 single-r2、focus、combo，交付映射为 single、focus、combo。仅交付 Markdown、CSV、JSON、NumPy 证据与复现脚本。没有提交实际对账信息。

