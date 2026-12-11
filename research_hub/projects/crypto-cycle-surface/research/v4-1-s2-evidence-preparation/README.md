# BTC v4.1 S2 数据证据重建准备

本次仅做准备性审计。已核对 S1 独立裁决入账为 ACCEPTED，输出 `next_task=null`。正式 S2 的范围由 Planning 审阅后决定。这里提供覆盖、证据分级、来源和成本待核项、样本上界，以及隔离方案。数据截止 2026-12-11 00:15 UTC；本机活动快照 generation 为 `0cf9cac60a6d4fdfb5bf9127e7fcf57c`。 [S1 裁决](https://github.com/chengquansen-comments/Quant/blob/1e05b93dca3ee7a6fc1aebd38aa44d8104df1348/research_hub/inbox/crypto-v4-1-s1-historical-scenario-review.review.v1.json) · [已入账状态](https://github.com/chengquansen-comments/Quant/blob/feef1d609847645c771e0be2d2803c5592a00aac/research_hub/projects/crypto-cycle-surface/tasks/v4-1-s1-historical-scenario-review/state.json)

- [24 项来源、时点、缺失、费用与可用性矩阵 CSV](inventory.csv) · [完整机器证据及 SHA-256](inventory.json)
- [隔离 Lab 方案与建议正式 Task 的边界](proposal.md)
- [冻结审计范围和候选来源](audit_scope.json) · [复算程序](audit.py)

## 先复用哪些数据

因子库查到 45 个种子因子定义，活动清单查到 117 个来源与序列组合。本轮逐项核对 24 项需求，其中 P0 为 11 项。是否有因子定义和是否有适用数据分开判断。未找到指本次核验范围内未发现；不能排除别处有未登记素材。 [逐项明细](inventory.csv)

| 优先级 | 数据和可复用范围 | 时点缺口与处置 |
| --- | --- | --- |
| P0 · MVRV 与 Realized Cap | MVRV 为 2010-07-18 至 2026-05-23，共 5,789 个连续日。直接 Realized Cap 字段在该冻结档未找到；同版市值、供应和 MVRV 的交集可得到 5,789 日隐含量。 | 缺历史首发、价格输入版次和接收、提交。隐含量与 MVRV 共用成本基底，只分配一个链上候选预算；若将来核验直接值，按相同口径比较。 |
| P0 · 其余链上估值 | 同一快照有 5,789 日发行价值，流入和流出归档从 2011-04-24 起，部分字段覆盖 5,509 日。Thermal Cap、盈亏供应、持有者成本盈亏与鲸鱼身份无可用目标版次。 | 发行价值没有同版手续费 USD 量；交易所总流没有鲸鱼身份。先核定义和字节版本；实体标签及链重组会改变历史。 |
| P0 · 现货量与主动方向 | Binance BTCUSDT 原始快照中从 2017-08-17 至 2026-10-21，**3,352/3,353 个日线**匹配总成交额，同样 3,352 日保存主动买入成交额。日线缺 1 天，比例 0.030%。 | 6 日有 15 分钟内接收线索，逐日发布与规范化提交证据仍不足。先从现有载荷恢复主动方向字段；目前无需引入逐笔下载。 |
| P0 · 资金费率 | 2019-09-10 至 2026-10-22，7,797 条，与原载荷全部匹配。按名义 8 小时桶检查为 7,797/7,797，另核非标准结算安排。 | 近结算收据为 0，批次收据未与规范化合格路径关联。结算时钟及标准化发布时间字段均须与实际可见时间分离。 |
| P0 · OI 与清算 | 活动清单及核验档案里没有找到这两项目标可用序列。 | OI 可先核官方历史统计覆盖；清算流存在抽样、节流与不完整历史风险。完整、可审旧史的供应许可及报价待核。暂不作首批。 |
| P1 · 宏观与金融条件 | 有 WALCL 和 ECB、BOJ、PBOC 部分资表，本机有各自批次拿到时间；有部分 FX、DGS10、DGS2、美元、利差及 GDP/CPI 初版。初版档案含 GDP 49 季、CPI 214 月。 | 本机未见适用 TGA/RRP 同版及政策预期带。部分 FX 为批量归档，缺旧首发时钟。WALCL 10 个严格状态日未形成原 365 日成熟标签。两年利率老档不构成预期。 |
| P2 · 行为与技术 | 地址和转账计数只能提供参与代理，已有部分 SEC 申报、成本和存货记录。 | 未发现统一可用的情绪/搜索初版档案、技术资本开支或生产率历史版本。先保留研究需求，等待合规来源和时钟。 |

日历缺失率按 UTC 日、有效月/季或名义 8 小时可明确的网格计算；节假日和异步多国事件未采用任意工作日日历推断缺失。结构化输出另分有效记录比例、最早日历观察、最早可核的发布字段或代理、本地首次接收、收据关联提交及版本数量。批量提交时间只说明该批版本可见。 [字段覆盖与证据时钟](inventory.json)

## 证据分级与提供方

| 类别 | 可用于什么 | 利用本轮数据的边界 |
| --- | --- | --- |
| A · 真实历史时点 | 历史决定截止前，针对同一版本具备真实发布依据、接收与规范化提交，可核原始载荷。 | M2b 的 WALCL 仅有有限严格状态观测。6 个近钟现货日只见证接收线索。当前 BTC 市场变量的严格共同样本为 0。 |
| B · 合法公开历史重构 | 使用确证的公开版次和适用发布日期规则重建 public-as-of。 | 现有 ALFRED 初版可用；Binance 原载荷可做历史路径和数据对照，只有另获首次发布与修订材料时才能为对应日期升级。链上重建需旧区块、确认规则、价格版次与许可。 |
| C · 历史归档 | 研究定义、机制、事件和未覆盖口径。 | 大部分长行情、链上和 DFF 归档属此类。存量协议继续保留 E1/E2 级别。 |
| D · 未来真实接收 | 有授权后从实际接收开始留存新版本、事件确认及标签。 | 微观盘口/清算、历史初版不可得的行为数据和严格候选时钟。独立前瞻仍为 0。 |

Coin Metrics 冻结社区仓库许可为 CC BY-NC 4.0。内部研究、后续商业用途和再分发需分别核对，不能因为公开下载而默认均获许可。Glassnode 有按指标区分的 PIT 版本，须向其核候选实际历史深度、是否初版、计费和合同。 [Coin Metrics 许可](https://github.com/coinmetrics/data#license) · [Glassnode PIT](https://docs.glassnode.com/data/point-in-time-metrics)

Binance 公共档说明日包在次日提供，且 2025 年起现货档时间戳使用微秒。公开 K 线包含主动买入成交额，目录与样本定义优先于外采。OI 公共统计端点、清算流的历史完整性和采样限制保持未确认；本轮未获取行情或接入端点。 [Binance 公共档](https://github.com/binance/binance-public-data) · [衍生品市场数据文档](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data)

宏观优先 ALFRED 原点可知版本，Fed 资产、财政部与纽约联储结果独立登记。CME 仅作历史预期潜在供方，价格与再许可待核。行为与技术线保留 Google Trends 抽样和归一化边界，SEC/BLS 用于申报/发布时钟。 [ALFRED 版次](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) · [Fed H.4.1](https://www.federalreserve.gov/releases/h41/) · [CME 历史数据](https://www.cmegroup.com/market-data/datamine.html) · [Trends 方法](https://support.google.com/trends/answer/4365533) · [SEC 数据接口](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [BLS 生产率](https://www.bls.gov/productivity/)

## 补齐后的研究上界

| 补齐路线 | 可改善的量级 | 仍然卡住的证据 |
| --- | --- | --- |
| MVRV / 直接 Realized Cap | 5,789 共同档案日可用于核对定义和版本。能用多少公开时点由供应商实际版次决定；本机严格为 0。 | 参考价有 3 段完整减半日期区间，现货仅 1 段；新增同市场观察不增加独立市场或自然周期。 |
| 现货成交额/资金费/主动方向 | 原 C 30 日候选联合档案 **2,324 原点/76 分离/1 完整折**。固定 Binance 父样本最多 **2,342/77/1**。同 BTC 参考档的 **3,713/122/2** 只限参考档覆盖敏感性。 | 严格共同为 **0**；无论怎样补齐同一已冻结 Binance 场所已有日线，都无法把已开始的原首折补成两个完整可评分折。 |
| 60% 深跌和新事件时钟 | 原 350 原点、14 分离标签；排除最大事件后 5，最大验证折剔除后 **0**。数据补齐能减少观测缺口和错误归类。 | 不能把过去截断窗口或多种阈值的重叠计作独立事件，独立尾部冲击数仍有限。 |
| 美元/收益率/活动初版 | 公开共同 55 月，严格共同 0。收益率与美元在 92 个公共月中有 **86 个**能计算连续三月变换；保留最少 60 个训练观察后，日历支持上界 **26 个**供后续检查。 | 暖机上限未拟合模型。BTC 同窗完整 NBER 周期仍为 0，未达到两个合格完整宏观周期。 |
| 未来隔离收据 | 假定原 C1 60 日暖机、C2 22 日暖机、30 日标签在信号日期之后 32 天成熟；首次成熟理论下界分别为 92 和 54 日。完备留存且按 31 日间隔取样，第 32 个分离标签最早为 1,053 和 1,015 日。 | 只给连续日历下界；不保证合格折、市场事件独立、端点如期发布或 5% 经济增量。 |

新数据可以改善时钟和标的共同窗。当前缺少的真实独立四年或多年度经济周期不能通过档案复制、交易所替换或扩大回填时段立刻产生。S0/S1 的三轴联合 0、原趋势负面、M1/M3 原准入门槛、365 日结案全部保留。 [计算与边界](inventory.json)

## 复算与成本

Python、DuckDB 与当前项目依赖齐备时，在隔离工作树签出代码 `b987383a4d8db8adc5c627b03698cad8b78beae5`。复算需原活动快照、本机版本和所记录的冻结 Git 对象。PowerShell 从仓库根执行。

    $env:PYTHONPATH=(Get-Location).Path
    python -B research_hub/projects/crypto-cycle-surface/research/v4-1-s2-evidence-preparation/audit.py H:/Quant <empty-output-dir> --code b987383a4d8db8adc5c627b03698cad8b78beae5

本轮外部数据采购 **0**。后续估工和授权边界在方案中单列。未启动运行器、下载数据、启用前瞻或效果实验。
