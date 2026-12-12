# 全天候研究的规划与执行 Loop

**ROOM 第二批尾损预警**　[预测、三比率和停止结论](room-tail/README.md) · [交互报告](room-tail/index.html) · [逐窗与成本比较](room-tail/comparison.csv) · [年度与压力窗口](room-tail/windows.csv) · [2008 年起三比率独立复核](room-tail/review.md) · [知识索引](knowledge.csv)

**ROOM 第一批调优**　[消融、滚动验证和停止结论](room-tuning/README.md) · [参数热力图](room-tuning/index.html) · [选档](room-tuning/selection.csv) · [账户比较](room-tuning/comparison.csv) · [独立复核与风险筛选](room-tuning/review.md) · [知识索引](knowledge.csv)

**独立研究 AW-RR-TQQQ**　[波动配平、联合调参与滚动验证](tqqq-retune/README.md) · [交互报告](tqqq-retune/index.html) · [分窗对照](tqqq-retune/comparison.csv) · [年度选档](tqqq-retune/selection.csv) · [独立复核与延迟口径限制](tqqq-retune/review.md) · [知识索引](knowledge.csv)

**阈值再平衡**　[七只 ETF 固定配比与偏离阈值](fixed-threshold-2008/README.md)

**恒定风险预算**　[六只 ETF 独立配置，BIL 目标为零](constant-risk-2008/README.md)

**固定资金比例**　[七只 ETF 独立配比，含 BIL](fixed-weights-2008/README.md)

**动量与股票风险预算**　[资金倾斜和风险预算迁移](momentum-budget/README.md) · [月末决策交互图](momentum-budget/index.html) · [全部回测](momentum-budget/replay.csv)

**动态切换**　[股票风险预算与 QQQ 配比](equity-switch/README.md) · [月度交互报告](equity-switch/index.html) · [市场状态诊断](equity-switch/conditions.csv)

**股票配置联合复验**　[股票风险预算 × SPY、QQQ 配比](equity-budget-grid/README.md) · [交互热力图](equity-budget-grid/index.html) · [全部场景](equity-budget-grid/comparison.csv)

**默认回测窗口**　[2008 年 6 月起的 31 个账户](history-2008/README.md) · [离线交互报告](history-2008/index.html) · [逐年收益和回撤](history-2008/annual.csv)

沿用原始口径，2008 年 5 月 30 日收盘生成首笔目标，6 月 2 日开盘从 10 万美元起账。更早数据只用于预热。[2012 年起的复验](history-2012/README.md)保留作窗口敏感性对照，历次裁决不变。

## 016–021 收益来源重构与联合验收

本批冻结股票多因子、ETF 风格轮动、防御资产移除、独立信用和趋势、组合风险分配与消融。终局对象为 RR020-RISK@1.0.0。

2016-01-04 至 2026-11-30 的 10bp 主窗中，动态组合净年化 8.2958%，回撤 12.8730%，低于母本年化 9.9087%。六项比较的等波动年化增量校正区间都跨零。移除 TLT 的历史诊断年化达到 10.1928%，扣除 2022 年后相对优势反转。个股组合缺少完整的历史申报时点、身份映射和退市结算，保留覆盖与价格诊断。

[本批结案](021_closeout.md) · [独立复核](016_021_review.md) · [执行证据索引](016_021/report.md) · [研究单](016_021_plan.md) · [版本与用途](016_021/versions.csv) · [输入与股票池规则](016_021/data_protocol.md) · [知识索引](knowledge.csv)

| 研究单 | 证据与账本 |
|---|---|
| 016 股票与风格 | [个股覆盖](016_021/stock_coverage.csv) · [数据缺口](016_021/stock_audit.json) · [ETF 总回报](016_021/016_asset_returns.csv) |
| 017 风格轮动 | [排名与信号](016_021/signals.csv) · [跟踪误差](016_021/017_tracking_error.csv) |
| 018 防御持有成本 | [单腿移除](016_021/018_defense.csv) · [贡献剔除](016_021/leaveouts.csv) |
| 019 信用、趋势、管理期货 | [配对归因](016_021/paired.csv) · [短窗](016_021/019_managed_futures.csv) |
| 020 多策略风险预算 | [资本与 Euler 贡献](016_021/budget_euler.csv) · [持仓与净值](016_021/daily/) |
| 021 终局验收 | [指标](016_021/comparison.csv) · [前沿](016_021/021_frontier.csv) · [统计区间](016_021/bootstrap.csv) · [裁决](016_021/result.json) · [复算](016_021/verify.py) |

## 010–015 收益来源与组合结构

本批以 S95-RB40 为研究母本。010 量化收益缺口，011–014 检查股票风格、信用压力、绝对趋势与跨市场配置，015 验收事先固定的联合方案及四项消融。主成本下，JOINT 净年化 6.2125%、最大回撤 12.4319%、日 ES95 为 1.1333%、Calmar 为 0.4997。净收益与 Calmar 未达标。六项全期主比较均未通过收益验收。

[终局结案](015_closeout.md) · [独立复核](010_015_review.md) · [批次冻结单](010_015_plan.md) · [版本与用途](010_015/versions.csv) · [完整报告及证据索引](010_015/report.md) · [六项裁决](010_015/result.json) · [知识库](knowledge.csv)

| 研究单 | 主要证据 |
| --- | --- |
| 010 收益缺口 | [收益来源](010_015/010_gap_attribution.csv) · [替换资金所需增益](010_015/010_required_premium.csv) |
| 011 股票结构 | [行业信号](010_015/industry_signal.csv) · [对母本及行业等权](010_015/paired.csv) |
| 012 信用与宽度 | [信号支持度](010_015/support.csv) · [成熟预测](010_015/012_expanding.csv) · [预测裁决](010_015/012_forecast.json) · [可见性](010_015/macro_visibility.csv) |
| 013 跨资产趋势 | [各槽信号](010_015/trend_signal.csv) · [分段与压力窗](010_015/periods.csv) |
| 014 跨市场及管理期货 | [完整及短窗账户](010_015/comparison.csv) · [持仓](010_015/daily/) |
| 015 联合配置 | [归因与消融](010_015/015_attribution.csv) · [统计区间](010_015/bootstrap.csv) · [贡献剔除](010_015/leaveouts.csv) · [离线复算](010_015/verify.py) |

## 001–009 终局归档

[九轮综合结案与正式裁决](009_closeout.md) · [009 独立复核](009_review.md) · [知识索引](knowledge.csv) · [双 Loop 登记](peers.json)

九轮研究已结案。既有可执行路径均未同时满足净年化超过 SPY、最大回撤 ≤15.7748%、日 ES95 ≤同期基线的 105% 和 Calmar ≥0.7207。正式基线为 ERC100-M4375@1.2.0，晋级候选及后续任务均为空。所有回放使用已见历史。

从 AW-RR-LOOP-003 起，Quant 项目的 AW-RR 研究线只使用两个 Codex 对话。调度仅取 [peers.json](peers.json) 的 `roles`。原评估与知识对话归入 `history_only`，保留前两轮历史。以 GitHub 固定提交为证据源。

| Loop | 职责 | 交付 |
| --- | --- | --- |
| 规划 | 查重、提出假设、冻结边界和停止条件，按原账本独立核对关键指标，作出裁决 | 研究单、简短复核意见、[知识索引](knowledge.csv)中的一行记录和下一步 |
| 执行 | 设计和运行边界内的实验，处理基准、归因、稳健性、失败证据和复现 | 一个带版本号的证据包，附固定提交、主指标、失败项和局限 |

规划按研究单编号和证据提交去重。执行在工作包内连续推进，完成后集中交接一次。规划优先读知识索引和结果摘要，按判据抽取必要的底层账本独立复算。账本或口径不符时，退回原编号补正。评估中断时保留待复核状态。正式晋级、改变硬边界和生产操作由用户决定。

## AW-RR-LOOP-009 分档保护与恢复

股票和美债组最近 21 日都落后 BIL 时，按连续确认进入保护。以 S95-RB40 为母本，用快速恢复和实际现金匹配对照检验分档恢复的增量。

10bp 下，分档保护把母本最大回撤从 15.2133% 降到 13.4724%，但日 ES95 只改善 2.83%，净年化从 8.3525% 降到 8.1626%。相对同现金、等波动及快速恢复对照的年化差均为负。

[冻结研究单](009_plan.md) · [版本与执行口径](009/versions.csv) · [报告与全部回放证据](009/report.md) · [同现金与等波动](009/matching.csv) · [独立复核](009_review.md) · [终局结案](009_closeout.md)

## AW-RR-LOOP-008 股票组与股票风险预算交互

四组统一采用 X1 的 50% 股票目标上限。用 A0、SPY40、A2 和 MIX40 检验股票构成与风险预算的交互。X2 的 E42 勘误限于历史事件计数。

主成本下，股票构成与风险预算的年化净对数交互为 +0.1369 个百分点，63 日区块区间为 [+0.0256, +0.2474]。MIX40 净年化 8.5975%，最大回撤 15.9917%，日 ES95 为 1.2649%。交互有历史支持，但回撤与尾部风险均超过准入门槛。

[X2 独立验收](X2_review.md) · [研究单](008_plan.md) · [版本及预算](008/versions.csv) · [结果和复现索引](008/report.md) · [交互分解](008/effects.csv) · [风险约束](008/comparison.csv) · [独立复核](008_review.md)

## AW-RR-LOOP-007 风险指标与尾部约束

每个决策月共用一组收益预测与可选资金配置。比较最大 Sharpe、最大 Sortino，以及在最大 Sharpe 上分别添加 CVaR 或 CDaR 上限的结果。

10bp 下，加入 CDaR 上限相对最大 Sharpe 提高净年化 0.3504 个百分点，回撤收窄 1.8030 个百分点。与 S95-RB40 相比，净年化低 0.5499 个百分点。三个直接检验的校正区间均跨零，三项配置检验均未通过。

[研究单](007_plan.md) · [版本表](007/versions.csv) · [报告与证据索引](007/report.md) · [全部回放指标](007/comparison.csv) · [尾部集中度](007/constraint_concentration.csv) · [独立复核](007_review.md)

## AW-RR-LOOP-006 盘中和隔夜收益能否区分配置优势

用当前合格配置相对 B 的目标权重差打分，比较过去一个完整月的盘中减隔夜收益与整月收益。先冻结选择，再检查下一月相对表现和连续账户的净收益。

197 个计分月的平均预测增量为 −1.27bp/月，相对同频率无择时参照为 −2.68bp/月。10bp 下净年化 7.8655%，最大回撤 16.1562%。预测与账户检验均失败，按研究单停止该版本。

[研究单](006_plan.md) · [版本与对照](006/versions.csv) · [报告与证据索引](006/report.md) · [分组检验](006/prediction_groups.csv) · [账户结果](006/comparison.csv) · [独立复核](006_review.md)

## AW-RR-LOOP-005 七资产战术模块消融

四个开关按基础动量、金债转移、RV10、DBC 保护排序。16 条路径共享 S95-RB40 的逐月资本比例与风控回退规则。以全开减单项关闭为主比较，同时计算八种背景的边际差异、Shapley 贡献及交互。

10bp 主比较中，基础动量、固定金债转移和 RV10 的净年化增量分别是 +0.8652、+0.2871 和 +0.7279 个百分点。DBC 保护使净年化下降 0.0320 个百分点，最大回撤收窄 0.0679 个百分点。四项增量的家族校正区间均跨零。关闭 DBC 保护时，103 个月因约束回到全开配置。

[冻结研究单](005_plan.md) · [版本表](005/versions.csv) · [完整报告与证据索引](005/report.md) · [单项移除](005/primary.csv) · [Shapley](005/shapley.csv) · [独立复核](005_review.md) · [隔离复算](005/verify.py)

## AW-RR-LOOP-004 上月配置优势能否延续

每月选择在上月胜出且连续两月均合格的配置。197 个可计分月份中，月均净对数收益比保留选择频率的无择时对照低 0.96bp。10bp 连续账户净年化 8.2051%，低于母本 8.3525%。持仓差异与额外交易费用都拖累了净收益。

[冻结研究单](004_plan.md) · [执行报告与完整账本索引](004/report.md) · [预测检验](004/prediction_groups.csv) · [净收益与归因](004/comparison.csv) · [独立复核](004_review.md)

## AW-RR-LOOP-003 三条路径的切换空间

在固定三条配置、相同事前风险上限和实际成交成本下，使用未来一个月信息逐月选择，10bp 和 20bp 的历史净年化分别达到 11.5081% 和 11.1623%。可事前执行的固定优先对照在两档成本下均由 S95-RB40 领先。理想选择用于测量事后机会，下一步须验证决策当时可观察的信息。

[上轮交接](002_handoff.md) · [研究单](003_plan.md) · [报告与完整账本索引](003/report.md) · [三分支比较](003/monthly_branches.csv) · [净值与持仓](003/daily.csv.gz) · [独立复核](003_review.md)

### 003 和 004 的离线复现

使用 Python 3.11，依赖版本见 [RR-2C 复现包](../rr-2c/reproduce-rr2c.zip) 内的 requirements-rr2c.txt。在包含本分支完整工件的仓库根目录运行以下命令，即可在临时目录恢复行情、重跑两轮并逐文件核对 SHA-256。本次复算两轮各有 10 项生成文件通过。[核对程序](verify_003_004.py)

```text
python reports/research/all-weather-return-risk-allocation/codex-loops/verify_003_004.py
```

## 首轮 AW-RR-LOOP-001

围绕 RR-2C 的 S95-J-MV 与 S95-RB40，核对同档风险资本下是否存在可重复的净收益增量。使用冻结提交 738e4eb816ed9fbdadbc63bad28aec06f887a2e2 的历史账本。规划写出下一项可证伪研究建议，执行重算，评估独立核验，知识记录结果及限制。启动范围截至本轮证据归档，下一项建议留在规划队列。

[RR-2C 冻结证据](https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/evidence_index.md)

### 首轮交付入口

[规划研究单](001_plan.md) · [执行复算](001_execution.md) · [全部 18 条成本与成交时钟结果](001_execution.csv) · [独立评估](001_evaluation.md) · [知识记录](001_knowledge.md) · [对话角色登记](peers.json) · [复算代码](check_001.py)

执行与评估对 10bp 常规开盘的年化增量复算一致，S95-J-MV 相对 S95-RB40 为 +0.0269 个百分点，最大回撤深 0.2882 个百分点。等波动收益增量的家族校正区间跨零，本轮结论为证据不足以支持晋级。规划队列的下一项建议是在相同目标权重下检验过滤小额月末交易能否节省费用并改善净收益。

## AW-RR-LOOP-002 小额月末交易过滤

10% 过滤规则有足够历史事件支撑回放。10bp 下实际跳过 28 次例行月末调仓，净年化较 S95-RB40 提高 0.0261 个百分点，换手下降 2.84%，费用解释了 30.69% 的配对净对数收益增量。三项均低于预先冻结的验收线。20bp 下净年化增量为正，两个成本口径的最大回撤及日 ES95 均达标。执行与独立评估均裁定该版本为 REJECTED。

[冻结研究单](002_plan.md) · [执行报告与复现命令](002/report.md) · [独立评估](002_evaluation.md) · [知识记录](002_knowledge.md) · [前置样本](002/support_gate.json) · [费用量级](002/fee_opportunity.md) · [指标与门槛](002/result.json) · [逐日账本和工件](002/) · [SHA-256](002/manifest.sha256.json)
