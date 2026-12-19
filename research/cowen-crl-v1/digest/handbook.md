# Benjamin Cowen 研究手册 · CRL v1.0

根据 3,135 期节目的英文字幕整理。首期为 2019 年 9 月 20 日，末期为 2026 年 12 月 10 日。下文的 17 张卡选取 27 期节目的 44 个时间点，供读者回到当时的讨论。

## 从三个问题开始

- 周期延长与收益递减能否分别检验？先读市场周期的两张卡。2022 年的修正涉及计时起点。
- 如何比较新旧风险图？先核对风险指标名称和版本。社交风险的输入在 2026 年增加了两项。
- 动态定投只有一个阈值吗？2020 年的节目已经讨论了多个版本，2026 年的回顾要与原始讨论一起看。

## 主题分布

| 主题 | 主标签期数 | 任意标签期数 |
|---|---:|---:|
| K1 市场周期 | 549 | 1199 |
| K2 长期估值 | 318 | 658 |
| K3 趋势与技术分析 | 854 | 1480 |
| K4 宏观经济 | 412 | 700 |
| K5 流动性与美元 | 74 | 253 |
| K6 相对强弱与轮动 | 477 | 951 |
| K7 风险指标 | 226 | 424 |
| K8 投资决策与仓位 | 64 | 211 |

每期最多三个自动标签，右列允许重叠。161 期缺少足够的主题线索，保留待复核。期数衡量内容覆盖，不代表观点可信度或独立预测次数。

## 跨年检索

下表统计清洗后段落中出现指定英文短语的节目数，每期每个短语最多计一次。包含访谈和质量待核节目。跨段断开的短语、拼写差异及同义表达可能漏计。首尾年份只覆盖部分月份。

| 英文短语 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | 总计 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 全部节目 | 56 | 481 | 803 | 369 | 324 | 342 | 356 | 404 | 3135 |
| lengthening cycles | 0 | 145 | 86 | 19 | 0 | 0 | 0 | 1 | 251 |
| diminishing returns | 3 | 90 | 124 | 53 | 13 | 31 | 29 | 11 | 354 |
| bull market support band | 0 | 30 | 258 | 94 | 95 | 136 | 124 | 78 | 815 |
| net liquidity | 0 | 0 | 0 | 0 | 32 | 31 | 5 | 11 | 79 |
| bitcoin dominance | 1 | 37 | 84 | 76 | 152 | 222 | 191 | 78 | 841 |
| risk metric | 0 | 129 | 44 | 14 | 25 | 35 | 22 | 31 | 300 |
| social risk | 0 | 0 | 0 | 7 | 42 | 65 | 32 | 22 | 168 |
| dynamic dca | 0 | 70 | 7 | 1 | 10 | 7 | 4 | 4 | 103 |

例如，2023 至 2025 年间，周期延长的英文短语没有命中，收益递减仍有 73 期命中。频次变化是找材料的线索。判断他是否改变看法，需再核对下方对应的原话与计时定义。

## K1 市场周期

### 周期会越来越长吗？

先固定起点，再讨论周期是否延长。把市场最低点换成减半日，得到的是另一个命题。

2020 年他倾向于周期延长，同时承认外推有不确定性。2022 年他明确收回了原先按周期底部计时的判断。

**研究口径与限制**　复核时分别记录底部至顶部、减半至顶部的天数。在当时尚未确认的顶部和底部只能作事后标签。

- 2020-03-29 · 提出　展示支持周期延长的图表，对固定四年周期存疑，也保留不确定性。 [Bitcoin: The evidence for lengthening cycles · 00:45](https://www.youtube.com/watch?v=6AwnlWBOTlQ&t=45s)
- 2021-07-19 · 澄清　把周期时长与底部到顶部的收益幅度拆成两个问题。 [Bitcoin Lengthening Cycles And Diminishing Returns · 00:29](https://www.youtube.com/watch?v=E4DYlUd2EfM&t=29s)
- 2022-05-07 · 修正　按原先周期底部起算的版本难以成立。从减半日起算也只略有延长。 [Bitcoin: Market Cycle Theory (No Lengthening Cycles) · 20:00](https://www.youtube.com/watch?v=D10xWiu157A&t=1200s)

### 周期变短，收益仍可能递减吗？

把持续天数与涨幅分开观察。即使时间假设被推翻，也要单独检验收益假设。

他比较历轮从低点到高点的涨幅。处于进行中的周期时，当下的累计涨幅还可能变化。

**研究口径与限制**　可比较同一起点定义下的峰值价 ÷ 谷底价 − 1。完整周期很少，不能把每日重复观察视为独立样本。

- 2021-07-19 · 定义　预期峰谷收益降低，同时强调这是独立于时间长度的判断。 [Bitcoin Lengthening Cycles And Diminishing Returns · 00:43](https://www.youtube.com/watch?v=E4DYlUd2EfM&t=43s)
- 2025-08-22 · 沿用　2025 年仍从周期低点出发讨论收益递减。 [Bitcoin - Diminishing Returns · 00:12](https://www.youtube.com/watch?v=972Lwizj9os&t=12s)

## K2 长期估值

### 对数回归带在解释什么？

用长期价格轨迹建立参照，观察熊市低点和泡沫高点在带内的位置。

早期节目讨论如何包住价格历史，以及历轮高点在不同轨道上的位置。拟合样本和参数改变时，历史位置也会改变。

**研究口径与限制**　复现需明确时间原点、拟合窗口、异常值处理和带宽。可检验的代理是仅用当时历史拟合的对数残差，不能标作原模型。

- 2019-11-14 · 构造　介绍覆盖历史价格的回归带和熊市时的相对位置。 [Bitcoin price prediction based on logarithmic regression · 00:32](https://www.youtube.com/watch?v=MpxxioVagcs&t=32s)
- 2019-11-14 · 比较　观察每轮峰值相对回归轨道的高度。 [Bitcoin price prediction based on logarithmic regression · 04:38](https://www.youtube.com/watch?v=MpxxioVagcs&t=278s)

### 价格离公允价值有多远？

把价格相对估值中枢的距离转成百分比，让不同价格量级的周期可以比较。

他提出随着周期推进，极端偏离可能减小，同时强调每轮市场与中枢的互动不同。

**研究口径与限制**　给定正的基准 F，百分比偏离可写成 P ÷ F − 1。基准线的估计误差会传递到偏离值，回归带本身仍需单独复核。

- 2021-07-18 · 观察　比较不同周期相对公允价值的延伸。 [Bitcoin Logarithmic Regression Extension · 00:45](https://www.youtube.com/watch?v=KthtymSX68I&t=45s)
- 2021-07-18 · 口径　讨论日频价格与公允价值的百分比差。 [Bitcoin Logarithmic Regression Extension · 01:01](https://www.youtube.com/watch?v=KthtymSX68I&t=61s)

## K3 趋势与技术分析

### 如何判断牛市支撑带是否守住？

把 20 周简单移动平均与 21 周指数移动平均之间的区域当作趋势参照。价格在带上、带内、带下可形成三种观察状态。

2020 年他解释了两条均线的来源。2023 年结合 2019 年走势，讨论失守后再度走弱的可能。2022 年还强调反弹遇阻的含义。

**研究口径与限制**　两条均线的上下界取两者的最大值和最小值。周线时区、收盘确认次数、跌破后如何恢复均须另行规定。

- 2020-11-16 · 定义　说明 20 周 SMA 和 21 周 EMA 的组合。 [Bitcoin: Bull market support band pushes higher! · 00:32](https://www.youtube.com/watch?v=ZaARl46LdO0&t=32s)
- 2022-05-07 · 失效　反弹被支撑带压回，成为其判断熊市的依据之一。 [Bitcoin: Market Cycle Theory (No Lengthening Cycles) · 02:25](https://www.youtube.com/watch?v=D10xWiu157A&t=145s)
- 2023-06-05 · 情景　若未能守住，讨论类似 2019 年后段走弱的可能。 [Bitcoin: Bull Market Support Band · 00:45](https://www.youtube.com/watch?v=oGnd0jIjcU8&t=45s)

### 死叉出现后为什么还能反弹？

均线交叉记录的是已经发生的相对价格变化。出现死叉后，价格仍可能反弹。

他把交叉当成滞后信息，并讨论反弹至均线附近又走弱的路径。

**研究口径与限制**　检验时把交叉前的跌幅和交叉后的收益分开，按此前跌幅相近的窗口做对照。均线周期必须与具体节目一致。

- 2023-09-12 · 解释　死叉出现时价格已经下跌，短期方向仍有多种可能。 [Bitcoin: Death Cross Rally · 01:01](https://www.youtube.com/watch?v=YHaoOIzHAp4&t=61s)
- 2023-09-12 · 情景　举例反弹至 50 日均线附近后再度走弱的路径。 [Bitcoin: Death Cross Rally · 15:21](https://www.youtube.com/watch?v=YHaoOIzHAp4&t=921s)

## K4 宏观经济

### 失业率很低，为什么仍讨论衰退？

同时看失业率的绝对水平、变化方向和经济衰退被正式确认的时点。

2022 年节目把收益率曲线、股市、失业率并列观察，指出在若干历史案例中，失业率开始上升早于衰退被正式确认。

**研究口径与限制**　数据必须按当时的公布日和初值保存。事后修订值和官方衰退日期只适合做复盘标签。

- 2022-08-30 · 背景　解释正常收益率曲线的期限结构。 [Macroeconomics: Yield Curve, Inflation, Unemployment, Stocks, and Recessions · 06:12](https://www.youtube.com/watch?v=uqOaVW3YRNA&t=372s)
- 2022-08-30 · 观察　比较失业率上升与衰退正式确认的先后。 [Macroeconomics: Yield Curve, Inflation, Unemployment, Stocks, and Recessions · 14:04](https://www.youtube.com/watch?v=uqOaVW3YRNA&t=844s)

### 萨姆规则如何量化失业率变化？

用失业率三个月均值与过去一年同口径低点比较。他介绍的警戒差值是 0.5 个百分点。

2023 年介绍定义，2024 年讨论信号已经出现。两期可用来区分事前规则和事后解释。这项规则来自 Claudia Sahm。

**研究口径与限制**　月度序列需固定低点窗口和数据修订版本。信号触发、衰退确认与资产收益是三个独立的检验问题。

- 2023-11-05 · 事前定义　介绍三个月均值及 0.5 个百分点门槛。 [Sahm Rule Recession Indicator · 02:14](https://www.youtube.com/watch?v=219_Oq8mL34&t=134s)
- 2024-08-03 · 触发后解释　说明规则来源，并结合 2024 年 7 月数据讨论。 [The Sahm Rule Recession Indicator has Signaled · 04:39](https://www.youtube.com/watch?v=R53p7rxuojg&t=279s)

## K5 流动性与美元

### 为什么缩表时净流动性未必同步下降？

美国口径的近似值为美联储总资产减去财政部一般账户余额，再减去逆回购余额。逆回购减少可以抵消一部分缩表影响。

他还讨论过把多国央行资产换算成美元的全球版本，以及以相对估值来观察流动性的用途。

**研究口径与限制**　三项要统一单位、频率和公布时点。美国口径与全球口径分别维护，后者还会受汇率变化影响。

- 2023-06-30 · 定义　给出美国净流动性近似式。 [Net Liquidity · 04:18](https://www.youtube.com/watch?v=Kmj-X99YenQ&t=258s)
- 2023-06-30 · 扩展　将多个央行的本币数据换算到美元。 [Net Liquidity · 08:00](https://www.youtube.com/watch?v=Kmj-X99YenQ&t=480s)
- 2024-02-08 · 机制　解释逆回购余额回落如何部分抵消缩表。 [Bitcoin: Net Liquidity · 02:03](https://www.youtube.com/watch?v=O2j6NKP_p2c&t=123s)

### 美元走强是否一定压制 BTC？

美元与 BTC 的关系会变。历史上相似的美元双底，可能对应完全不同的 BTC 路径。

在 2026 年的复盘中，他承认低估了 BTC 突破五月高点的可能。当次美元和 BTC 一同走强，破坏了他依据前例推演的路径。

**研究口径与限制**　这是一条本人事后纠错记录。原预测的发布时间尚需回溯，不能从复盘日期反推预测时点。

- 2026-09-23 · 承认错误　原先以为 BTC 无法突破五月高点，后来突破。 [Bitcoin: Where I Went Wrong · 00:37](https://www.youtube.com/watch?v=iWBLplyqhl4&t=37s)
- 2026-09-23 · 解释　先前美元双底对应 BTC 局部高点，这次两者同涨。 [Bitcoin: Where I Went Wrong · 04:44](https://www.youtube.com/watch?v=iWBLplyqhl4&t=284s)

## K6 相对强弱与轮动

### BTC 市占率上升意味着什么？

先区分美元价格与相对份额。BTC 价格下跌时，若其他资产跌得更快，BTC 的市场份额仍可能上升。

他还指出稳定币扩张会影响市占率拐点。讨论资金从小币种转向大币种时，要核对分母包含哪些资产。

**研究口径与限制**　基准为 BTC 市值 ÷ 总市值。敏感性检查可将稳定币从分母中扣除。两版都依赖一致的币种覆盖范围。

- 2023-06-05 · 反例　回顾 BTC 美元价格下跌时市占率仍上行的例子。 [Bitcoin: Bull Market Support Band · 03:16](https://www.youtube.com/watch?v=oGnd0jIjcU8&t=196s)
- 2024-07-25 · 范围　整体轮动允许个别山寨币跑赢 BTC。 [Bitcoin Dominance · 01:07](https://www.youtube.com/watch?v=MW4DHOltFJ8&t=67s)
- 2024-07-25 · 分母　解释稳定币市值为何会改变观察到的底部时间。 [Bitcoin Dominance · 03:38](https://www.youtube.com/watch?v=MW4DHOltFJ8&t=218s)

### ETH/BTC 能否代表山寨市场？

ETH/BTC 直接描述以 BTC 计价的 ETH 强弱。他把这个比值当作观察更广泛山寨资产的窗口。

2023 年他承认比值曾出现超预期反弹。2024 年强调观察整体而非挑几种赢家。

**研究口径与限制**　比值使用同一时间点两种资产的美元价格相除。要检验代表性，还需和当时可交易资产中跑赢 BTC 的比例比较。

- 2023-05-28 · 路径偏差　他原先预期继续下跌，实际出现反弹。 [ETH/BTC Outlook · 02:04](https://www.youtube.com/watch?v=pGFSZ7D6AJk&t=124s)
- 2024-08-08 · 用途　将 ETH/BTC 与山寨市场整体表现联系起来。 [ETH/BTC Outlook · 00:58](https://www.youtube.com/watch?v=HSoU4_72nZQ&t=58s)

## K7 风险指标

### 屏幕上的 Risk Metric 指哪一种风险？

必须先辨认图表。早期风险指标提到价格、时间、波动率和收益递减。后来还有整合价格、链上与社交信息的综合风险。

0 到 1 是风险刻度。节目中的 0.6 不应直接解释成 60% 的下跌概率；同一刻度上的不同模型也可能给出不同读数。

**研究口径与限制**　已知输入和方向，尚缺精确变换、权重与历史版本。研究代理须独立命名，无法由示例阈值反推出原始曲线。

- 2021-06-03 · 早期输入　列出价格、时间、波动率和收益递减。 [Bitcoin Risk Metric · 00:27](https://www.youtube.com/watch?v=uNP-25pnOCk&t=27s)
- 2024-06-06 · 模型并存　明确提到另有包含链上和社交信息的风险模型。 [Bitcoin Risk Metric · 01:08](https://www.youtube.com/watch?v=eNfPSaRxpG0&t=68s)
- 2025-03-26 · 综合风险　明确说出价格、链上、社交三部分。 [Bitcoin Social Risk · 00:41](https://www.youtube.com/watch?v=hKE3L08xeMo&t=41s)

### 多项链上指标如何合成风险？

将多个不同量纲的链上指标映射到 0 到 1 的共同刻度，再组合成链上风险。

节目提及 MVRV Z-score、交易费、市场市值与热资本等变量。自动字幕对个别指标的拼写有误，需要对照图表。

**研究口径与限制**　归一化使用的历史边界、权重和缺失值处理均需复核。任何回顾性归一化都要防止使用未来极值。

- 2023-04-27 · 构造　先对不同链上指标归一化，再组合。 [Bitcoin On-Chain Risk · 01:14](https://www.youtube.com/watch?v=RnHjL8bt8fU&t=74s)
- 2023-04-27 · 构成　口头列举链上分项。 [Bitcoin On-Chain Risk · 01:34](https://www.youtube.com/watch?v=RnHjL8bt8fU&t=94s)
- 2023-04-27 · 用途　将风险水平与分批进出联系起来。 [Bitcoin On-Chain Risk · 03:08](https://www.youtube.com/watch?v=RnHjL8bt8fU&t=188s)

### 社交风险的输入发生过什么变化？

社交风险试图描述散户对加密市场的关注度。指标版本决定了两张历史图能否直接比较。

2025 年他列出 YouTube 订阅、观看和三类 X 关注数据。2026 年新版本增加 Coinbase 应用相对排名和 Google Trends 的 Bitcoin 搜索热度。

**研究口径与限制**　分别记录五类输入版与扩展版。新增来源会改变历史序列，不能把今天重算的分值当作当时可见的数据。

- 2025-03-26 · 五类输入　YouTube 两项，加上 X 上的分析师、交易所和公链关注数据。 [Bitcoin Social Risk · 08:30](https://www.youtube.com/watch?v=hKE3L08xeMo&t=510s)
- 2026-03-31 · 更新背景　数据积累后改进指标，并在图中比较新旧曲线。 [Bitcoin: An Improved Social Risk Metric · 01:40](https://www.youtube.com/watch?v=WwzQ6gjktHs&t=100s)
- 2026-03-31 · 新增两项　说明应用排名和 Google 搜索趋势的加入。 [Bitcoin: An Improved Social Risk Metric · 02:48](https://www.youtube.com/watch?v=WwzQ6gjktHs&t=168s)

## K8 投资决策与仓位

### 动态定投为何设置观望区？

风险低时分档增加买入，风险高时分批卖出。设置观望区可以减少在阈值附近反复买卖。

2020 年同一期里就出现过以 0.5 为界和以 0.4 至 0.6 为观望区的不同方案。2026 年他回看旧视频，再次解释这一设计。

**研究口径与限制**　示例属于不同偏好或方案。需分别核实风险指标版本、资金档位、执行频率和费用，不能直接用示例替代完整策略。

- 2020-09-07 · 方案一　以 0.5 为分界，并列举其他风险偏好。 [Bitcoin Risk Analysis: Dynamic DCA · 05:21](https://www.youtube.com/watch?v=gzURqQtFfw4&t=321s)
- 2020-09-07 · 方案二　展示买入与卖出之间留出观望区的做法。 [Bitcoin Risk Analysis: Dynamic DCA · 06:10](https://www.youtube.com/watch?v=gzURqQtFfw4&t=370s)
- 2026-12-07 · 回看　解释阈值附近频繁来回交易的问题。 [Bitcoin Dynamic DCA · 03:08](https://www.youtube.com/watch?v=wts_fE_rfDU&t=188s)
- 2026-12-07 · 举例　再次展示低于 0.4 买入、0.4 至 0.6 观望、高于 0.6 卖出的示例。 [Bitcoin Dynamic DCA · 03:38](https://www.youtube.com/watch?v=wts_fE_rfDU&t=218s)

### 动态定投在什么条件下才可执行？

要在风险进一步下降时增加投入，前面就需要保留可用现金。执行者能否持续持有现金，是选择方法的约束。

他用固定金额的周度定投作比较，也指出若无法保留现金，常规定投可能更适合执行者。

**研究口径与限制**　可检验问题是同一初始资金和外部入金安排下，保留现金的机会成本能否被低风险区的额外投入补偿。比较时需计入闲置现金。

- 2023-09-25 · 对照　以某年年初开始每周固定金额投入为例。 [Bitcoin DCA Simulation · 03:17](https://www.youtube.com/watch?v=5eFP14IA5f0&t=197s)
- 2026-06-14 · 约束　讨论能否持有现金对执行方式的影响。 [Bitcoin Dynamic DCA: How I Navigate Crypto · 19:39](https://www.youtube.com/watch?v=hx_neha7BVQ&t=1179s)
- 2026-12-07 · 资金安排　较高风险档只投入一部分，为进一步下降留出现金。 [Bitcoin Dynamic DCA · 02:46](https://www.youtube.com/watch?v=wts_fE_rfDU&t=166s)

## 范围与复核

2026 年 12 月 11 日目录共 3,242 期，收录 3,135 期，约 1,132 小时。未收录的 107 期中，97 期未发现英文轨，9 期受限流影响，1 期未检出有效字幕。

清洗后共 112,024 段。按相邻画面中的重复行去除滚动重叠，保留口语、原始措辞和段落时间。6,349 段命中订阅或推广提示。407 期因直播或标题特征标记为发言人待核。11 期有语种、语音密度或尾段覆盖疑点，默认从阅读器检索结果隐藏。

卡片的口径与限制包含整理者提出的验证方法。字幕中的数字、专有名词和依赖图表的描述仍需对照原视频。讨论日期按频道上传日记录，多个时期的陈述分别保留。未对预测胜率、投资收益或因子有效性作实证判断。
