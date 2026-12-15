# 机制库与因子注册表

## 经济问题

技术能力和采用率的提升可以先推动软件、组织和设备投入。互补投资的入账、交付与生产率兑现并不同步。[生产率 J 曲线](https://www.nber.org/papers/w25148) 提示要把投入和效率拆开度量。半导体销售、实物产出、库存和设备开支各有自己的时钟。R02 使用的 [IPG3344S](https://fred.stlouisfed.org/series/IPG3344S) 还覆盖其他电子元件，不能识别 AI 最终需求或单独证明技术革命。下一步分别标注下单、交付、确认收入和可见日期，避免预设各产业轮动顺序。

增长与通胀影响政策和贴现率，信用供给另受中介风险承受能力制约。[美联储的超额债券溢价研究](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) 启发拆分预期违约与剩余溢价。HY−IG 为评级差，不能充当 EBP。DGS2 和信用不能互换。保留增长与通胀四象限作为宏观条件之一。以后检验同一政策环境里信用收缩是否伴随更重的左尾，必须比较新增信息与价格已反映的预期。

[脆弱增长](https://www.newyorkfed.org/research/staff_reports/sr794.html) 研究经济增长的条件分布。这里借鉴其左尾视角，将目标改为未来路径损失概率，属于跨领域假设，没有复现论文的 GDP 结果。[芝加哥联储说明](https://www.chicagofed.org/research/data/nfci/current-data) 提醒 NFCI 会修订。R11 将变量定义拆成首版序列、共同发布版本和事后版本，R12 仅让可见信息进入模型。

[Parkinson 的区间估计](https://www.cmegroup.com/trading/fx/files/michael_parkinson.pdf) 和[后续区间波动率研究](https://www.nber.org/papers/w8162) 提供 R03 的方差特征。即使波动估计更有效，仍可能无法降低路径事件的概率误差，R04 为实际反例。[发行方的 SOXS 说明](https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs) 将目标限定于单日。R06 对实际产品按逐日高点核算，不能将误差全部归因于每日重置，盘中与收盘、基准差异和费用也会造成差异。

## 因子与假设索引

|族|输入和假设|证据与边界|
|---|---|---|
|F1|首版 HY OAS−IG OAS 的 21 个共同观测变化|仅覆盖审计，R02，不足以声称独立增量|
|F2|DGS2 首版差与广义美元 21 期对数变化|R01、02 均未入围。广义美元不等于 DXY|
|F3|篮子中 7 日跑赢 BTC 的比例代表相对参与度|R05 对 BTC 未通过，仅两腿发现期|
|F4|NFCI 四周变化衡量金融收紧|R02、11、12，严禁事后末版快照|
|F5|BTC 七日资金费率和、ETH/BTC 相对趋势、BTC 21 日趋势|R01、05，资金费率须每天三笔。相对方向不支持转仓|
|F6|SOXX/QQQ 21 日趋势、IPG3344S 三个月变化、五日振幅、SOXS 上影风险|R01–04、06–10，三项盘中相关候选失败|
|F7|VIX 对数水平、QQQ 与 TLT 的 63 会话对数收益相关性|R01、02，VIX 至少滞后一日，相关性不使用含息收益|

经济机制、增量预测和扣费后的策略优势分别记账。无预测增量不能否定整套经济机制，发现经济机制也不得直接形成交易结论。公式、样本、失败判据以各轮设计和可执行代码为准。

## 第二阶段机制与反证索引

|族|额外信息|边界与反证|
|---|---|---|
|F8|[Cboe](https://www.cboe.com/tradable-products/vix/vix-historical-data/) 科技相对波动、近期和季度期限比、波动率的不确定性|[R21](r21/scores.csv) 真实 SOXS 标签，三者均未通过|
|F9|[Crypto carry](https://www.bis.org/publications/working-paper-1087-crypto-carry) 启发比较两币持有压力，永续结算费率差不等于到期基差|[R23](r23/state.md) 换简单对手后仍无独立增量|
|F10|全球销售三月同比与同版美国产出三月同比的差，另考察 [SEC](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 申报库存变化|[R24](r24/state.md) 仅一个相对风险阳性，[R27](r27/state.md) 季首位置不稳|
|F11|[加密共同因子](https://www.nber.org/papers/w25882) 提示控制市场共同变化，成交活跃交易对占比另比总量|[R25](r25/state.md) 仅交易所归档，不能证明历日全币覆盖|
|F12|[周内周期](https://academic.oup.com/jfec/article-abstract/22/1/224/6759403) 区分典型振幅与极端路径|[R30](r30/state.md)、[R33](r33/state.md) 两个版本有历史增量，[R32](r32/state.md) 高振幅证据不足|
|F13|[宏观公告风险](https://www.federalreserve.gov/econres/ifdp/files/ifdp1376.pdf) 启发用预排会议日，先控制完整星期|[R36](r36/state.md) 会议子集与全窗结论不同|
|F14|[隔夜与盘中分解](https://conference.nber.org/confer/2015/APf15/Lou_Polk_Skouras.pdf) 启发拆开 SOXS 前收至高点，BTC 已完成日线作开盘前更新|[R37](r37/state.md)、[R38](r38/state.md) 日期重叠，三项均未通过|
|F15|[币安公开归档](https://github.com/binance/binance-public-data) 中未平仓原币数量变化|[登记](design39.md)，不替代账户杠杆或清算数据|

论文和官方资料仅提供机制或来源。原论文的目标与这里的条件预测检验不同，各项结论限于本项目的冻结模型和样本。

|族|新增检验|支持与反证|
|---|---|---|
|F16|DGS2 首版与评级差变化的逐季线性分解|[R41–43](r43/state.md) 每组低侧事件不足|
|F17|用已成熟外推误差校准次日振幅分位|[R45](r45/state.md) 近一年不稳，覆盖率和误差要分开|
|F18|VXSMH 对 VXN 的相对信息|[R48](r48/state.md) 退两个会话后样本不足|
|F19|预排美国休市和 UTC 20 时日历迁移|[R50](r50/state.md)、[R54](r54/state.md) 未达到全窗或时长条件|
|F20|SOXL 相对成交活动|[R52](r52/state.md)、[R53](r53/state.md) 无法代表净持仓|

|族|后续证据|结论|
|---|---|---|
|F21|[纽约联储利率](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates) 有担保与无担保隔夜差|[R60](r60/state.md) 各资产未通过|
|F22|[Deribit](https://insights.deribit.com/exchange-updates/deribit-launches-volatility-index/) 期权信息相对已含日历的模型|[R63](r63/state.md) ETH 在复杂对手上改善不足|
|F23|[申报内比较](design64.md)的累计资本开支|[R65](r65/state.md) 不能从固定样本推断产能投资收益|
|F24|[逐柱实现方差](design68.md)与开盘前后越线|[R70](r70/state.md) 未优于 Down 或当日区间，[R71](r71/state.md) 早触及显著影响口径|
|F25|滚动观察已存续空头离原始损失线的距离|[R74](r74/state.md) 账户状态有用，标准化额外信息不通过|
|F26|一次信息原点直接预测未来 3–9 日的典型振幅|[R75](r75/state.md) 仅前置记录，[R78](r78/state.md) 为历史参照|

|族|机制或控制|反证路径|
|---|---|---|
|F27|[投资与现金流](https://www.nber.org/papers/w26060)相关的营业利润利息覆盖变化|[R81](r81/state.md) 只有六公司，未胜原模型|
|F28|[平均相关](https://www.sciencedirect.com/science/article/abs/pii/S0304405X10000437)反映个体共同波动|[R83](r83/state.md) 价格短期风险目标不支持稳定增量|
|F29|用当时波动单位重放训练期历史不利路径分布|[R86](r86/state.md) 后段反向，[R89](r89/state.md) 高波动组长期参照失衡|

|族|独立状态或来源|边界|
|---|---|---|
|F30|[季度基差](design90.md)与[链上费用](design93.md)|R90–94 不把合约换月缺口补成可交易价格|
|F31|[跨市场分割](https://mitsloan.mit.edu/cfi/trading-and-arbitrage-cryptocurrency-markets)与 USDT 计价差|[R96](r96/state.md) 日末并非同步报价|
|F32|[盘前状态](freeze102.md)、[同钟 VWAP](design104.md)、[亚洲市场](design106.md)|R102 只验证时钟推进，后两项不通过|
|F33|既有外推误差再校准|[R109](r109/state.md) 平均偏差改善但整体损失变差|
|F34|[稳定币结算需求](https://www.bis.org/publications/working-paper-1219-stablecoins-money-market-funds-and-monetary-policy)|[R111](r111/state.md) 两年样本与弱对手均限制解释|

|族|新增信息与关键对照|证据与边界|
|---|---|---|
|F35|[台积电公告日期与营收](r115/state.md)|[R116](r116/state.md) 相对收益未胜零预测|
|F36|[初始损失线与剩余距离](r126/state.md)|进到次日仍需保留原锚，未胜同刻 PZ|
|F37|[CFTC 杠杆头寸](r130/state.md)|[R131](r131/state.md) 周报后段仅八个阳性，保留隔离期纠错|
|F38|[主动成交、笔数与金额](r143/state.md)|[R147](r147/state.md) ETH 增量延迟后收缩|
|F39|[美国现货产品流量](r149/state.md)|BTC 去最佳年反向，ETH 样本短|
|F40|[交易对集中度](r153/state.md)与等权主动方向|[R155](r155/state.md) 给成员缺失设上下界，复杂对手均负|
|F41|[CPI 与就业发布](r158/state.md)|已知星期及盘前价格后未见额外信息|
|F42|[分钟波动与连续分量](r175/state.md)|[R202](r202/state.md) 时段分解也未通过|
|F43|[信用供需分离](r188/state.md)和[央行资产与货币数量](r190/state.md)|[R193](r193/state.md) 末版反例，[R228](r228/state.md) 重叠相位|
|F44|[英文百科阅读](r206/state.md)|[R207](r207/state.md) 直接风险与[R208](r208/state.md) 相对方向均负|
|F45|[同一盘前时刻 ETF](r210/state.md)|[R211](r211/state.md) 去两个区块后反向|
|F46|[FINRA 成交标志](r214/state.md)与[报告存量](r217/state.md)|[R218](r218/state.md) 连续回补比例仍不稳|
|F47|[30 日隐含方差](r222/state.md)|BTC 复杂对手有改善，未胜直接报价，只有 23 个分离窗口|
|F48|[备选现金应计标签](r230/state.md)|集中两次除息，只作结算敏感性，禁作提前量|
|F49|[仓位与人数比值](design232.md)|仅聚合档案，无法识别同一账户的行为|

|族|独立信息|反证|
|---|---|---|
|F50|[行业期权相对现货成交](design236.md)|[R237](r237/state.md) 成交覆盖变动，SOXS 风险增量为负|
|F51|[七家公司 8-K](design238.md) 的已知接收状态|[R240](r240/state.md) 披露日优势在后段不稳定|
|F52|[毛利相对资产与库存占用](design241.md)|[R243](r243/state.md) 版本不合，[R245](r245/state.md) 按新增量仍不足|
|F53|[两个场所的结算差](design246.md)|按完整自然日和原始费率间隔，不以单一场所代表整体|

|族|机制与输入|结论边界|
|---|---|---|
|F54|[盘前概率分解](design252.md)与[组内漂移](r255/state.md)|事后区分度提高不等于校准改善|
|F55|[行业 ETF 份额变化](design256.md)与[净值差](design258.md)|R257、259 在共同日期均未获支持|
|F56|[美国财政拍卖](design260.md)的一级交易商竞争获配|[小额压力](r263/state.md)显著改变单笔预测，但剔除后仍未胜|
|F57|[双币同步与相对波动](freeze267.md)|两张受限卡，同属 F12 日历。近期[美元报价](r280/state.md)与[直接市场](r278/state.md)均有反证|
|F58|[方向半协方差](design275.md)|[同日负向波动](r276/state.md)解释了大部分特征变化，增量未过线|
|F59|[报价停更](design283.md)及三角价格一致性|[选择效应](r282/state.md)不能事先使用目标日成交|

|族|机制与输入|证据边界|
|---|---|---|
|F60|[三角报价](design284.md)与[报价颗粒](design287.md)|R286 第一阶段两年不足，未胜成交量控制|
|F61|[货币沟通窗口](design289.md)|[R291](r291/state.md) 单独报告会前首版与现值信用|
|F62|[定期会议的固定时段](freeze295.md)|[R303](r303/state.md) 下午有效范围不延伸到会前，不能替代触及|
|F63|[第三个周五](design304.md)|收盘前一小时未支持|
|F64|[上次公告预告早盘发布](freeze309.md)|[R310](r310/state.md) 日历缺失与失准需回退|
|F65|[实际发布前后上行与下行距离](freeze319.md)|[R322](r322/state.md) 方向跨期不一致|
|F66|[跨市场共同反应](freeze326.md)|[R331](r331/state.md) 事件重合且全窗增量不足|
|F67|[发布后盘前振幅](freeze330.md)|[R332](r332/state.md) 个别区块敏感|
|F68|[同版商业票据](design333.md)|区分中介融资、资产支持票据和非金融企业融资|

## 宏观周期 · R411–417

[政策动作和贷款调查](r411/state.md)按可见季度和经济覆盖季度分别记录。政策、标准和需求为三列，禁止用两年期利率代替政策动作。企业净收紧加入实际 GDP 首报模型的[负结果](r413/comparison.csv)保留为反证。增长和价格各用同一版本的最近两季折年速度减此前两季速度，方向组合仅作描述。历史版本的 99 次改写及 3 个资料缺口见[复算表](r414/quarterly.csv)。[机制与限制](MACRO.md)

## 宏观扩展机制 · R418–600

|编号|可测信息与主协议|关键识别限制|
|---|---|---|
|F69|[增长、价格半年速度与动量](design414.md)|[已知端点](r457/state.md)可预测部分滚动反转，不等同真实收缩|
|F70|[专业调查与首报误差](freeze430.md)|[方向和连续量](r431/state.md)必须分开，调查直接值是强对手|
|F71|[有效利率与评级差](design430.md)|[市场与调查](r432/state.md)的信用定义不同|
|F72|[按月可见的工时、许可与初请](design438.md)|[当时尚未公布](r441/state.md)的经济变化可能已经发生|
|F73|[专业意见分歧](freeze451.md)|高影响原点集中，不能由预测误差推出投资收益|
|F74|[公告窗口货币新闻](design464.md)|全样本主成分与正交化值只能做事后诊断|
|F75|[短端利差](freeze478.md)|须对照零变化和利差直接估计|
|F76|[到期同比基数](design485.md)|已知基数和新增的涨价压力分开|
|F77|[收益率期限溢价](design492.md)|ACM 为估计标签，不能倒填为真实历史输入|
|F78|[股债关联](design498.md)|同向概率不等于新转向概率|
|F79|[四轴确认事件](design514.md)|[首次触发日](r528/state.md)与被观察的经济月份不同|
|F80|[周度利率曲率](freeze542.md)|加密标记价、交易时钟与篮子接缝须逐行核对|
|F81|[中国累计社融与 M2](design543.md)|先扣政府债券，保留发布时间和累计口径|
|F82|[广义货币更新](design550.md)|同版端点、后期修订和定义变化分开|
|F83|[倒挂与失业率](design558.md)|历史峰谷与公告日期只能事后核验|
|F84|[消费与投资广度](design584.md)|不能将会计构成当成多个独立样本|
|F85|[四轴条件领先关系](design593.md)|不用短期共振替代跨时期预测检验|
|F86|[季度独立负对照](design608.md)|保留滚动标签，检验机械改善幅度|
|F87|[信用存量与偿债](design622.md)|拆开名义分母、共同利率和实际可用日|
|F88|[美国偿债方法切换](design651.md)|禁止将旧终点重估当作新观测|
|F89|[就业收缩占比](design644.md)|行业宽度受总量和共同危机影响|
|F90|[能源相对核心物价](freeze670.md)|石油板块相对回报未通过独立检验|
|F91|[半导体工业生产](design671.md)|生产数据修订与股票提前反应分别验证|
|F92|[企业利润](design683.md)|调查口径断点不拼接|
|F93|[首次反向决议](design690.md)|阳性窗口按首次决议日去重|
|F94|[第二次确认](design698.md)|以原倒挂时钟评价，未等到也保留|
|F95|[住宅开工](freeze718.md)|两季首报改善依赖少数窗口|
|F96|[按揭与国债变化差](design719.md)|训练历史范围外严重外推|
|F97|[美元四币组合](design722.md)|共同美元风险与事后行业相关分开|
|F98|[家庭和公司债务](design728.md)|按经济终点和当时版本分离存量、增长和重估|
|F99|[调查中的信用预期](design736.md)|个人利差的中位数与不同利率中位数相减有差异|
|F100|[四轴数量转向](design742.md)|按首次经济季度和确认期分别去重|
|F101|[货币和价格分歧](design749.md)|不同门槛与样本年代会改变结论|
|F102|[增长首季预警](freeze768.md)|调查需要胜过已知基数和当季调查平铺|
|F103|[增长回升与市场](design769.md)|不按事后是否命中过滤价格|
|F104|[制造业月报](design776.md)|必须保留过去公告的季调数据和实际发布时间|
|F105|[中国月度生产和价格](design790.md)|月末的经济所属月与研究可用月分开|
|F106|[公告前 PPI](freeze803.md)|当月估计不等于未来月份预测，CPI 为负对照|
|F107|[产成品和居民价格的对照](design810.md)|口径接缝与重估档分开|
