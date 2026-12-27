# SV01–03 方法与复现索引

[完整结论](README.md) · [离线看板](catalog/SV01-SV03.html) · [版本绑定](catalog/SV01-SV03.binding.json) · [文件清单和校验值](manifest.json)

## 边界与版本

实现依据为《系统总体拓扑结构》6.2、《策略数学引擎》组合风险贡献与资本守恒、V7 原版和降频修订、J01 默认检阅、《进化计算引擎》z2-robustness@1.0.0。所用 J01 已先核对 active_portfolio_review 及上游只读校验。相关历史材料为 [SW04](../z8-sw04-20261227/README.md)、[五行基础定义](../z8-j01-20261225/reports/z3/five-elements-cycle-potential-v1.0.md) 及目标仓原始归档。以旧共同日收盘与当时已完成的加密日切为准，未回填 2026-12-24 新时钟。读取已保存的 SOXX、SMH 与 SPY 历史日线，SPY 复权与两只行业 ETF 的分红口径可能存在差异。未发起任何账户查询或交易。

- SV01 组合共 158 条路径。原始试验在第一条路径前因没有可转发的观察回调中止，[原协议](interrupted/protocol.json)与[失败记录](interrupted/failed_run.json)保留。修订仅处理可选回调、恒定配平与基准核验的区别和配平重试保留原规模。[正式研究协议](run/protocol.json)冻结于首轮收益之前，[结果与哈希](run/results.json)另存。SV02、SV03 依次冻结并保留前面的结果。没有任何独立前瞻，研究注册与正式授权相互独立。
- 组合以 10 万 U 起连续净值为主，主压交易成本 10 / 30 基点，加密参与率上限 1% / 0.5%，另做 7.5 万 U 每期归位，归位不清库存。日线决定交易点。模拟沿用原 345、195、351 与交易所历史档位。长窗 V7 用已含费的净收益，原生窗按 94 期模拟数量，次开盘代理用于长窗第三仓。原生窗只覆盖 2026-07-29 至 12-10。
- SV01 的组合干预先核未经折减的原预算，保持上一期未折减 V7 名义的占用。原生库存用原预算与未平实际数量的较大者；原生前期未折减时沿用实物模拟。原目标与 V7 日收益均乘相同倍率。原调拨系数为 1−(1−预留)×原 V7 倍率；新系数再将原 V7 倍率乘本次折扣。系数日差的绝对值乘原 V7 总名义比例和成本，替换原调拨费，仅将新增费用从第三仓归属改列到 V7。实际账本只扣一次。原生按模拟成交扣费，不加该代理调拨费。SV01 无法独立剥离从信号收盘到下一开盘的隔夜损益，必须配合 SV02 理解。
- SV01 名称以 Z8.SV01- 开头、@0.1.0 结尾。failure 为主，new 只准首档，stock 仅连续确认，no-energy 与 no-market 分别撤掉上下行变化及大盘过滤，unit-beta 固定 β=1，slow 要求连续修复，repair 只看双涨，negative 不看突破，heat 首档也需能量减弱，weak-both 仅双工具同向，SOXX / SMH 单尺替换。邻域为 15/30 高点、3/7 观察窗、42/84 大盘回归及每档 2/3 点。控制用 constant-gross 与 constant-sector，倍率依据实际平均占用拟合并从头重放，只用于归因。允许误差 0.0001；V7 平均名义或行业方向匹配不等于三仓总名义完全相等。
- T 日行业对数变化 r 为 SOXX 与 SMH 的对数变化各半。β 取 T−63 至 T−1 的行业与 SPY 变化协方差除以 SPY 方差，残差 r−βrSPY。U、D 为最近 21 期 r 的正部和负部各自均方根。突破取过去窗口不含当日，当前收盘只能改变其后的权限。前缀截断复核 350、982、1183 期。没有把上行与下行空间近邻预测用作调仓信号。
- “木”以 WX02 的 SOXX、SMH 几何市场尺从下方收复 21 期均线且快线不高于 63 期均线为起点，隔离 21 期，期末外尺上涨为成功；早期参与按 V7 每期净贡献占期初权益的前 5 期之和跨事件平均。独立回撤分段以归一 V7 序列为准，按峰值至收复计一次，最大深度至少 10%，谷后不足三期留空。原生只取子窗内完整事件。火以 J01 的 V7 净贡献为正日为分母并列整账捕获，土看日历回撤平方均值开根，金按最差向上取整 5% 共同期净收益和独立深回撤，水按原生 V7 请求量乘信号锚价加权兑现。五行是职责，阶段是观察分层。相关结果不能作为多份独立统计支持。
- 组合单期三仓贡献之和为 r，累计各仓 rᵢ×log(1+r)/r 得可加对数贡献，r=0 时乘数取 1。自然日复合年化，Calmar 用共同收盘最大回撤。Sharpe、Sortino 以 252 期年化；日历水下天数不含前高与收复日。组合冲击为四币 −40%、SOXS +45%、SOXL −45%、SPY −15% 及 1.05 倍分档维持保证金。另以新旧各工具名义取大、行业单日 3 倍、行业与 SPY 下跌 5%、加密跌 15% 和第三仓预留的 5% 估计先买后卖压力。首期排除，不能据此估计真实强平概率。
- 延迟一日分原延迟、单次移位和只延迟 V7 倍率。vhalf、vstale 为 V7 倍率调整一半与减额延后两次机会；half、stuck、thin、cross5 对长窗主要检验加密成交，overlap 对第三仓换仓意向阻断旧卖。不能把这些替代项解释为真实 V7 委托成交。旧 V7 原规则中的同档周首增配限制仍然生效。
- 22 条含 J01 的正常路径按双成本较低 Calmar 排名。原 13 段逐次、前三交叉与逐年切回基准重放；所有策略信号状态平行推进，切换时真实模拟持仓延续。第 631 号起每 126 期扩展与 504 期滚动，训练从 126 后开始，隔一日，非重叠首尾 126/252，6/8 块 PBO 与 DSR（本族、历史至少 2,808 加本族的敏感性）。本族 8 块 PBO 4.29%，6 块 20%，8 块中 53/70 次训练选中原 J01。全历史搜索次数及独立前瞻不足，本族结果不能覆盖失败。
- 独立 V7 采用主压外层费用 20 / 40 基点及年借款率 5% / 10%，原内层净损益和真实模拟开盘记录延续。SV02 的 19 个正常版本沿用 SV01 的观察与确认，代入原 V7 影子收盘的持有方向；增购对照在上限及原免调后取 max(原拟倍率×限制系数, min(原拟倍率,原有倍率))。原有倍率按开盘估值计算，只决定数量，不创设交易时点。SV03 的 9 个正常版本检验均线 16/21/26 和最低漂移 0.5/1/1.5 点等。SV02 的配平尝试未达容差，时序为分段选择诊断，SV03 另做真实切换。各自局部试验族均无法支持跨轮独立验证。
- standalone.csv 是组合上游归一 V7 净收益代理，含不同保护与分配路径。它与原始 2,499 日 V7 账户不是同一账本，主窗主成本有 118 个收益期存在差异。对原 V7 的结论优先看 open 与 drift 两份次开盘原账本。

## 逐项数据

[SV01 路径索引](run/index.json) · [SV01 压缩证据](run/paths.npz)

- [组合逐日目标、损益和执行](run/actions.csv)
- [涨跌、回撤中上涨与作用日分解](run/contrast.csv)
- [按 21/63 期行业周期分组](run/cycle.csv)
- [压力、市场残差与倍率](run/daily.csv)
- [连续作用段和随后三期](run/interventions.csv)
- [恒定名义与行业方向整账重放](run/matched.csv)
- [组合收益、尾损、换手和资金](run/metrics.csv)
- [逐年、入篮前后](run/periods.csv)
- [主窗、延迟和时序结果](run/rb_compare.csv)
- [正负贡献与有效事件](run/rb_concentration.csv)
- [DSR 与自相关修正](run/rb_dsr.csv)
- [逐段撤回](run/rb_events.csv)
- [本族概览](run/rb_family.csv)
- [训练和选择日期](run/rb_folds.csv)
- [审核结果](run/rb_gates.csv)
- [事后逐仓等名义归因](run/rb_matched.csv)
- [相邻参数](run/rb_neighbors.csv)
- [PBO 与平局](run/rb_pbo.csv)
- [逐窗记录](run/rb_periods.csv)
- [训练验证组合](run/rb_splits.csv)
- [头尾非重叠胜率](run/rb_windows.csv)
- [回撤谷底及恢复参与](run/recovery_events.csv)
- [J01 归一 V7 净收益代理](run/standalone.csv)
- [方向机会与动作数](run/support.csv)
- [五行与三仓贡献](run/sv.csv)
- [外部修复事件](run/wood_events.csv)

**SV02 独立开盘**　[协议](open/protocol.json) · [封存结果](open/results.json) · [账户](open/outer.csv) · [操作](open/orders_open.csv) · [审计](open/tests_open.csv) · [路径索引](open/index_open.csv) · [证据](open/exact.npz)

**SV03 漂移微调**　[协议](drift/protocol.json) · [封存结果](drift/results.json) · [账户](drift/drift.csv) · [操作](drift/drift_actions.csv) · [审计](drift/drift_tests.csv) · [路径索引](drift/drift_index.csv) · [证据](drift/drift.npz)

[SV01 目录登记](catalog/run.json) · [SV02 目录登记](catalog/open.json) · [SV03 目录登记](catalog/drift.json)

## 独立复核

保留 Git 原始字节及目录结构，在本目录使用 Python 3.10 以上及 NumPy 运行 `python -B verify.py`。核对所有文件哈希和日历、信号、三仓净损益、五行指标、主要窗口、事件及独立开盘净值。用 `python -B board.py` 重新生成交互看板。压力分档、原生撮合和全量审计需要原工作区的冻结输入与研究模块。压缩证据以 index 的路径编号为前缀，nav、cal、legs、gross、target、held、filled 分别为共同收盘净值、日历净值、分仓损益占比、名义占比、目标、期末实物或代理持有、请求和成交。sv 为调整系数、原 V7 倍率、额外调拨费和原费用。独立开盘档案用 n 加编号存净值、g 加编号存收盘名义比例。

[独立复核脚本](verify.py) · [信号](signal_sv.py) · [组合适配](replay_r2.py) · [组合回放](study_r2.py) · [事件](episodes.py) · [计量](calculate.py) · [封存](seal.py) · [SV02](outer.py) · [SV03](drift.py) · [组合看板](view.py) · [整合看板](board.py) · [首次适配](replay.py) · [首次回放](study.py)

原 Quant 根目录的完整重放按 study_r2.py、seal.py、outer.py、drift.py、board.py、verify.py 顺序，用 `python -B research/z8-sv01-20261227/文件名` 运行。需要旧 SW02 引擎、历史研究输入与中止记录。原始研究目录在 data/local/soxs_template/research 下，分别为 z8-sv01-r2_20261227、z8-sv02_20261227 和 z8-sv03_20261227。交付未包含私有账户或委托数据。
