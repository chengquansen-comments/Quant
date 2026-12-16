# P2｜AI 产业资产池与业务敏感度审计

资产池按已发行基金的公开投资范围、底层收入机制、流动性和可用历史建立。企业财报用于验证它们实际卖什么、收入如何确认及盈利约束。基金历史保留基金当年的真实持仓和指数调整结果。个股举例只提供业务证据，未回填进任何历史组合。

## 冻结的宽池和精选池

| 收益机制 | 宽池 | 精选池 | 取舍依据 |
|---|---|---|---|
| 生产 | SOXX、SMH、GRID、DTCR | SOXX、GRID、DTCR | 在芯片供给之外保留电网设备和租赁互联。SOXX 与 SMH 按净值口径重叠 70.11%，SMH 更集中于头部，此处只取一个半导体 ETF |
| 应用 | IGV、SKYY、CLOU、QQQ | IGV、SKYY | IGV 为企业软件，SKYY 补充大型云平台、算力租赁和网络；两者重叠 22.95%。CLOU 与 SKYY 重叠 34.19%，名义日成交额较低。QQQ 留在宽池观察方向性科技 Beta |
| 价值 | XLV、IBB、IHI、ROBO | XLV、IHI、ROBO | 分别承接成熟医疗需求、设备耗材、工业自动化。XLV 与 IHI、ROBO 的重叠为 14.48%、2.69%。IBB 的临床与融资风险单独观察，AI 原生药企权重太小，无法单独建立收益通道 |
| 治理 | CIBR、HACK、BUG | BUG | 只保留一只主题 ETF。BUG 与 CIBR、HACK 重叠 52.12%、71.37%，继续叠加主要增加同一批安全公司的权重。BUG 与 IGV 仍重叠 19.77%，独立治理收益需要单独检验 |

这两组是资产定义与信号覆盖的对照。多基金并列并不构成互补证据。当前用精选池实施的任何历史测试都属于经过回顾性标的选择的假设检查，历史滚动验证只隔离模型更新所能看到的数据。对首轮留出结果不作前瞻解释。P2 的历史边际收益、加减池对照与各组边际风险以主实验同窗账本为准，筛选时未按回测收益排名。 [宽池与精选池](pools.json)・[重叠证据](overlap.csv)

## 生产红利

| 细分业务 | ETF 实际渠道与证据 | 现金流质量和证据边界 |
|---|---|---|
| GPU | SOXX、SMH 持有 NVDA、AMD；NVIDIA 披露数据中心计算与网络收入，AMD 披露数据中心收入 | 产品有已实现收入。客户、产品代际、上游供货承诺和出口限制会使盈利波动放大。数据中心收入还包含非生成式 AI，AMD 也包含通用服务器 CPU。 [NVIDIA 10-Q](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000075/nvda-20260726.htm)・[AMD 8-K](https://www.sec.gov/Archives/edgar/data/2488/000000248826000121/q22026991.htm) |
| 定制芯片 | SOXX、SMH 持有 AVGO；Broadcom 披露 2026 财年第三季 AI 半导体收入 167 亿美元，将定制加速器与网络作为驱动 | 已商业化，订单和少数客户暴露集中。AVGO 同时有 VMware 基础设施软件，股票收益受两种业务影响。 [Broadcom 8-K](https://www.sec.gov/Archives/edgar/data/1730168/000173016826000076/avgo-08022026x8kxex99.htm) |
| 存储 | SOXX、SMH 持有 MU；Micron 在 10-K 明确 HBM、服务器内存和数据中心 SSD 支持 AI 工作负载 | 已有可观测产品销售。HBM 收益和更广的 DRAM/NAND 供需、价格及扩产风险混在一起。 [Micron 10-K](https://www.sec.gov/Archives/edgar/data/723125/000072312526000023/mu-20260903.htm) |
| 晶圆制造 | SOXX、SMH 持有 TSM，SMH 权重更高；台积电披露先进制程量产及高性能计算客户需求 | 晶圆量产具有真实规模和利润，利用率决定经营杠杆，资本开支、地区和大客户风险显著。 [台积电 2025 年报](https://investor.tsmc.com/static/annualReports/2025/english/index.html) |
| 先进封装 | SOXX、SMH 通过台积电的 CoWoS、SoIC 间接覆盖，部分供应链工具形成补充 | 封装服务是可验证业务。ETF 没有独立封装收入及利润权重，不能由台积电总收益反推出纯封装 Beta。 [台积电 3DFabric 年报](https://investor.tsmc.com/sites/ir/annual-report/2025/2025%20TSMC%20Annual%20Report.E.pdf#page=53) |
| 半导体设备 | SOXX、SMH 持有 AMAT、LRCX、ASML，SOXX 另有 KLAC 等成分；生产过程有真实设备和维护支出 | 新设备订单与晶圆厂扩产相关，存量维护收入有缓冲。先进制程与一般设备需求并存，政策限制也影响收益。 [iShares SOXX](https://www.ishares.com/us/products/239705/ishares-semiconductor-etf) |
| 高速网络 | SOXX、SMH 通过 AVGO、MRVL 及 NVDA 间接覆盖。应用池 SKYY 季末 ANET 占 3.62%，于是应用股回报也含建网资本开支。Arista 披露核心业务包括 AI、云和数据中心网络 | 网络设备的交付收入和软硬件服务并存，超大客户合同集中。保留这一交叉暴露，避免把所有 SKYY 收益解释为下游应用。 [Arista 10-K](https://www.sec.gov/Archives/edgar/data/1596532/000159653226000013/anet-20251231.htm) |
| 光通信 | QQQ 持 LITE 约 0.24%，ROBO 通过 COHR 约 1.22% 的交叉持仓间接覆盖。Coherent 的 10-K 披露数据中心光模块和相关产品 | 高速光连接是实质收入渠道。两个主要客户各超过公司收入 10%，且有工业及其他市场。精选池缺少可单独识别的光通信 ETF 敞口。 [Coherent 2026 年报](https://ir.coherent.com/static-files/268405dc-6938-44c0-9e35-ad8a7f93ef5e#page=9) |
| 电力 | GRID 含发电、电力公用事业与设备公司。新增算力和现场电力需求可带来负载和设备需求 | 电厂电价、监管核价、能源结构及资金成本主导许多成分的收益。缺少仅按 AI 用电售电收入筛选的 ETF 历史。 [First Trust GRID 产品](https://www.ftportfolios.com/retail/etf/etfsummary.aspx?Ticker=GRID) |
| 电网 | GRID 的 PWR、ETN、HUBB、Schneider 等覆盖工程承包、设备和输配电。2026-12-07 电气元件约 29.69%，工程承包约 11.08% | 基建订单及在手项目有收入能见度。Eaton 的电力类客户横跨数据中心、公用事业、工业、地产和航空等，有利润但不能将总订单归因给 AI。 [GRID 发行商持仓](https://www.ftportfolios.com/Retail/etf/ETFholdings.aspx?Ticker=GRID)・[Eaton 10-Q](https://www.sec.gov/Archives/edgar/data/1551182/000155118226000040/etn-20260930.htm) |
| 数据中心设备及散热 | DTCR 通过 HPE、SMCI 等容纳部分设备，GRID 有 JCI 和 Schneider 等暖通和电力设备公司。Vertiv 的电力与散热是核实机制的个股样本，未纳入回测篮子 | DTCR 主要风险仍为租赁和通信塔，11 月末 AMT、EQIX、DLR、CCI 合计 54.85%。EQIX 的经常性租金、互联收入和新建机房资本开支同时存在。缺少可等价替代专业机柜供电或液冷现金流的长历史篮子。 [DTCR 11 月末持仓](https://assets.globalxetfs.com/funds/holdings/dtcr_full-holdings_20261130.csv)・[Equinix 10-Q](https://www.sec.gov/Archives/edgar/data/1101239/000110123926000180/eqix-20260930.htm)・[Vertiv 10-K](https://www.sec.gov/Archives/edgar/data/1674101/000167410126000008/vrt-20251231.htm) |

## 应用红利

| 细分业务 | ETF 实际渠道与证据 | 现金流质量和证据边界 |
|---|---|---|
| 云平台 | SKYY 的 9 月全仓中，MSFT、AMZN、GOOGL、ORCL 合计约 13.56%。SKYY 也含 DOCN、CRWV 等专门云服务，以及 ANET 等设备 | 净需求可由计量云服务和订阅体现。Microsoft 2026 年财报云毛利率为 66%，明确受 AI 基建与 AI 产品使用成本共同影响。云收入增长不保证新增资本盈利。 [SKYY 基金规则](https://www.ftportfolios.com/retail/ETF/ETFsummary.aspx?Ticker=SKYY)・[Microsoft 10-K](https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm) |
| 模型 | IGV、SKYY、QQQ 通过微软、谷歌和其他平台部分代理模型推理及产品分发 | 多家头部模型开发商缺少贯穿历史的上市证券。公开平台未分列完整模型收入、成本和分成，无法建立纯模型收益篮子 |
| 企业软件 | IGV 通过 CRM、NOW、MSFT、ORCL 等覆盖已付费的软件产品。SKYY 和 CLOU 提供云服务与行业软件边际对照 | 合同续约、席位和消费计量形成经常性收入，原有客户增长、新增 AI 功能定价、股权激励和厂商销售投入须分别看待。 [iShares IGV](https://www.ishares.com/us/products/239771/)・[Salesforce 10-Q](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000190/crm-20260731.htm) |
| Agent 及 AI 原生应用 | IGV 通过 Salesforce Agentforce、Microsoft Copilot 和企业软件间接覆盖。Microsoft 报告 Copilot 付费席位，Salesforce 的 Agentforce Apps 类别含原有企业应用、灵活额度及 Slack | 付费席位或消费是比产品宣布更强的业务证据。无法把整段软件类别当作 Agent 增量收入。AI 原生应用的独立现金流和连续可交易历史不足。 [Microsoft 年报](https://www.sec.gov/Archives/edgar/data/789019/000119312526427876/d62902dars.pdf#page=3)・[Salesforce 10-Q](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000190/crm-20260731.htm) |

## 价值红利

| 细分业务 | ETF 实际渠道与证据 | 现金流质量和证据边界 |
|---|---|---|
| 成熟医药 | XLV 通过 LLY、JNJ、ABBV、MRK 等覆盖药物终端需求，LLY 与 NVIDIA 建立 AI 研发合作 | 现有药品收入和临床成果可以追踪。AI 合作属于产品开发阶段，对药品净收入、研发费用率和成功概率的因果贡献尚缺。 [State Street XLV](https://www.ssga.com/us/en/intermediary/etfs/state-street-health-care-select-sector-spdr-etf-xlv)・[Lilly 合作公告](https://investor.lilly.com/news-releases/news-release-details/nvidia-and-lilly-announce-co-innovation-ai-lab-reinvent-drug) |
| AI 制药 | IBB 中 RXRX 约 0.11%，可在宽池反映极小的 AI 原生研发敞口。其他相似公司上市时间更晚或仍为未上市公司 | 研发合作与里程碑可以收款，量产药物现金流和经常性利润仍待验证。Recursion 的 SEC 文件说明仍需现有资金、融资或合作付款支持运营。该业务无有效独立 ETF 收益序列。 [Recursion 10-Q](https://www.sec.gov/Archives/edgar/data/1601830/000160183026000098/rxrx-20260630.htm) |
| 医疗设备 | IHI 的核心为 ABT、ISRG、MDT、IDXX 等。ISRG 2025 年器械与附件收入 60.2 亿美元，医院手术量形成存量使用需求 | 设备、耗材及维护提供不同现金流渠道。IHI 前十占 75.65%，三只最大持仓占 44.16%。能够验证医疗终端需求，不能用总器械收入代表 AI 收入。 [IHI SEC 持仓申报](https://www.sec.gov/Archives/edgar/data/1100663/000100472626011095/0001004726-26-011095-index.htm)・[Intuitive 10-K](https://www.sec.gov/Archives/edgar/data/1035267/000103526726000010/isrg-20251231.htm) |
| 科研工具 | XLV 持有 TMO、DHR，提供仪器、分析、耗材和相关服务。Thermo Fisher 有公开 AI 科研工作流合作 | 活动受生物制药预算和研究机构拨款影响。合作项目还无法验证研究效率带来的利润分成。 [NVIDIA 与 Thermo Fisher 公告](https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-BioNeMo-Platform-Adopted-by-Life-Sciences-Leaders-to-Accelerate-AI-Driven-Drug-Discovery/) |
| 机器人 | ROBO 通过 FANUC、ISRG、PTC、ROK 等覆盖工业和手术机器人与使能部件 | 销售和售后来自实际使用，采购会随工厂及医院投资周期波动。基金内部分成分暴露于半导体和科技估值。 [ROBO 发行商](https://www.roboglobaletfs.com/robo) |
| 工业自动化 | ROBO 带来控制器、传感、软件、物流自动化及工业场景。ROK 财报划分智能设备、软件与控制、生命周期服务 | 生命周期有部分年度经常性支持收入；工业产能、新订单和行业周期仍决定主要波动。AI 产品并未单列收益，不能把 ROBO 视为对科技的天然缓冲。 [Rockwell 10-K](https://www.sec.gov/Archives/edgar/data/1024478/000102447826000048/rok-20260930.htm) |

## 治理红利

| 细分业务 | ETF 实际渠道与证据 | 现金流质量和证据边界 |
|---|---|---|
| 网络安全 | BUG、CIBR、HACK 共持 PANW、CRWD、FTNT、ZS 等，分别覆盖平台、终端、网络连接与存量运营 | PANW 的下一代安全 ARR 和 RPO 可追踪。并购会影响增长、成本和时间序列口径，安全预算的必要性也无法直接推出股票防御。 [Palo Alto Networks 10-K](https://www.sec.gov/Archives/edgar/data/1327567/000132756726000023/panw-20260731.htm) |
| 数据安全 | BUG 通过 RBRK 约 3.67% 和 VRNS 约 3.29% 持有数据保护渠道 | Rubrik 2026 财年订阅收入占总收入约 96%，GAAP 净亏损约 3.49 亿美元。订阅续约有质量，获客、股份支付、不同合同记账和盈利能力仍需分别核对。 [Rubrik 10-K](https://www.sec.gov/Archives/edgar/data/1943896/000194389626000013/rbrk-20260131.htm) |
| 机器身份 | BUG 持有 SAIL 4.51%、OKTA 5.72%，PANW 的业务并入 CyberArk。SailPoint 披露机器身份和 AI Agent 的治理范围 | SailPoint 2026 财年订阅收入占 94%，2025 年 2 月为该公开实体 IPO；它没有本轮长窗的独立可交易记录。机器身份收入未单列。 [SailPoint 10-K](https://www.sec.gov/Archives/edgar/data/2030781/000203078126000003/sail-20260131.htm)・[Palo Alto Networks 10-K](https://www.sec.gov/Archives/edgar/data/1327567/000132756726000023/panw-20260731.htm) |
| 权限管理 | BUG 的 SAIL、OKTA 与 PANW 同时覆盖身份治理、访问授权和特权访问 | 权限收入多数与身份平台的年度订阅收费合并。缺少独立于机器身份主题的收益数据，避免按两只资产重复计入风险预算。 [Okta 10-Q](https://www.sec.gov/Archives/edgar/data/1660134/000166013426000069/okta-20260731.htm) |
| 审计 | 安全平台有合规及可审查的权限记录。工作流审计公司 WK 在 CLOU 11 月末持仓为 2.29%，属于应用池交叉暴露；BUG 缺审计专门覆盖 | 软件订阅和制度合规可以产生收入，尚缺真正针对 AI 审计的公开持续现金流和可交易基准。 [CLOU 11 月末持仓](https://assets.globalxetfs.com/funds/holdings/clou_full-holdings_20261130.csv) |
| 抗量子安全 | 企业安全平台和互联网基础设施公司可能取得加密迁移需求，但现有 ETF 只提供低可识别度的间接敞口。NIST 发布的相关标准提供技术与制度时点 | 目前未找到长期可交易并分列抗量子安全利润的资产篮子。量子计算产业收入和防御预算是不同机制，未拿量子计算 ETF 填补。 [NIST 2024 年 8 月标准公告](https://www.nist.gov/news-events/news/2024/08/nist-releases-first-3-finalized-post-quantum-encryption-standards) |

## 数据质量、重复持仓与可交易范围

| 新增基金 | 含分配行情首日 | 至 2026-11-30 交易日 | 11 月 30 日止 21 个交易日名义美元成交额中位数 | 持仓观察日 |
|---|---:|---:|---:|---|
| DTCR | 2020-10-29 | 1,528 | 2,523 万 | 2026-11-30 发行商 |
| SKYY | 2011-07-06 | 3,874 | 3,304 万 | 2026-09-30 SEC N-PORT |
| CLOU | 2019-04-16 | 1,917 | 600 万 | 2026-11-30 发行商 |
| IHI | 2006-05-05 | 5,175 | 1.53 亿 | 2026-09-30 SEC N-PORT |

新增四只基金均无存续区间缺日、零成交标记或无效行情。DTCR 在公开市场以 VPN 开始交易，2024-04-01 更名并更换代码；行情从真实开始交易日期起录入。SKYY 在 2019-06-24 更改了指数名称与规则，之前数据只代表旧规则下真实交易的基金。SMH 采用现基金 2011-12-20 起边界，拒用同代码的前身历史。两组都含 DTCR，共同价格窗口从 2020-10-29 起。若使用 210 个日收益，最早完整指标观测为 2021-08-31 收盘，次交易日才可应用。更长窗口只能用单独登记、覆盖更早上市资产的代理，不能给 DTCR 回造历史。 [DTCR SEC 更名文件](https://www.sec.gov/Archives/edgar/data/1432353/000143235324000221/R2.htm)・[SKYY SEC 规则变更](https://www.sec.gov/Archives/edgar/data/1364608/000144554619002446/etf2_skyy497k.htm)

全部 15 只基金的成交额和成交量以同口径保存在 `liquidity.csv`。中位名义美元成交额从 600 万美元（CLOU）到 368 亿美元（QQQ），精选中流动性较低的是 ROBO（约 1,057 万美元）；这些数字用于横向筛选。买卖价差、开盘盘口、压力时段成交深度仍缺，不能由日成交额换算执行容量。 `holdings.csv` 含 1,019 行，`overlap.csv` 含 105 组非自身比较；权重按两方各自 NAV 权重取较小值求和。新增基金用截止日前两种时点，沿用的首轮持仓多数为 12 月 7 日，因此混合时点重叠只服务本轮现状取舍及明示重叠，绝不馈入截止 11 月 30 日的历史信号与回测。不同上市地股类可能少匹配。 [流动性表](liquidity.csv)・[持仓快照](holdings.csv)・[数据证据](evidence_manifest.json)

真实 ETF 历史自动包含当时基金持有的落后公司和已退出成分。研究从现存基金中选择标的，仍有基金级生存者偏差，缺失历史清算及合并产品的完整选择集。单名财报也只作为具体业务的例证，不能据此给每只基金标定收入纯度。直接可见的是 GPU、定制芯片、内存、光通信、设备、云订阅和安全订阅等已入账业务。Agent 与模型收入拆分、工业和医疗领域 AI 生产率、机器身份、审计及抗量子安全现金流仍需单独数据集。精选池的用途是缩小可复盘经济假设，四个组别的存在本身无法证明各组有独立的收益因子。

## 本地复现

从工程根目录在 QuantSaaS 数据研究 Python 环境执行 `python -m tools.ai_all_weather.layered.asset_inputs`，可从冻结原始文件重建含分配行情和资产池。首次抓取增加 `--collect`。运行 `python data/local/ai_all_weather/layered/assets/build_evidence.py` 可重建持仓、重叠与流动性表。来源、版本、日期及原件哈希见价格和持仓账本。 [行情清单](price_manifest.json)・[持仓清单](evidence_manifest.json)
