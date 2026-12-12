# AW-X X2 独立复核与 RR-5 适用范围

**规划裁决：接受 X2 的历史可行性诊断及账户账本，用于 RR-5 的 2×2 归因。** 压力事件 E42 按下文勘误处理。维持 X2 的 NO_PROMOTION 和空候选。原始任务为 `x2-feasibility@1.0.0`，运行号 `aw-x2-feasibility-v1`。本记录是 AW-RR 双 Loop 的独立复核，历史 Hub 的 `RESULT_READY` 状态由原登记保留。[原始任务](https://github.com/chengquansen-comments/Quant/blob/4d57a06748bdc06ff234e0f03638d0ef91086c29/research_hub/projects/ai-all-weather/tasks/x2-feasibility/task.json) · [X1 验收](https://github.com/chengquansen-comments/Quant/blob/d957e9a2380aaf9b6f00583a4820d200d73d5820/research_hub/projects/ai-all-weather/tasks/x1-qqq/reviews/aw-x-x1-planning-review-20261211-v1.json) · [X2 固定证据](https://github.com/chengquansen-comments/Quant/blob/441161e9c7c8375a2c3b620117e539532224a9cb/reports/research/all-weather-excess-return/x2-feasibility/evidence_index.md)

## 账本与边界

核对 X2 提交 `441161e9c7c8375a2c3b620117e539532224a9cb` 的 31 个归档文件、源码摘要及 X1 输入。使用冻结七资产总回报面板及 X1 的 55,278 条原始账户成交，按开盘成交额、BIL 净划转与收盘持仓独立重建 225 个账户。另按 X2 协议重算八个固定配置及三个事后现金配平对照的 99 个账户。合计 324 个成本与时钟组合，净年化、最大回撤与日 ES95 的最大绝对误差小于 10⁻¹²。A0、A4、A6 相对 SPY 的逐日收益分解残差小于 10⁻¹²。原程序先写出协议再计算 F2，仓库将协议和结果合并在同一提交，无法由 Git 时间线单独验证预注册先后。[协议](https://github.com/chengquansen-comments/Quant/blob/441161e9c7c8375a2c3b620117e539532224a9cb/reports/research/all-weather-excess-return/x2-feasibility/protocol.json)

| X2 主口径，单边 10bp | 净年化 | 最大回撤 | 收盘股票资金超过 50% 的天数 |
| --- | ---: | ---: | ---: |
| A0，SPY，股票风险预算 25% | 7.4406% | 15.7748% | 40 |
| A2，SPY 与 QQQ 各半，预算 25% | 7.9727% | 16.3257% | 57 |
| SPY40，SPY，预算 40% | 7.9146% | 15.4363% | 152 |

H1 和 H5 复核一致。固定增配 SPY、QQQ 相对 A0 分别增加约 0.45、0.92 个净年化百分点。18 个非控制配置中，满足股票目标与回撤上限的 A0、SPY10、SPY40 都落后于同期 SPY 的 11.3693%。SPY40 在三者中领先，仍差 3.4547 个百分点。若再要求每次收盘实仓均 ≤50%，合格数为零。事后现金匹配及未来信息路径只作诊断。10bp 等波动对 A0 的 13 组比较在 21、63、126 日区块下共 39 个校正区间复算一致，63 日校正下界为正的有零组。[可行前沿](https://github.com/chengquansen-comments/Quant/blob/441161e9c7c8375a2c3b620117e539532224a9cb/reports/research/all-weather-excess-return/x2-feasibility/executable_frontier.csv)

## H2 至 H4 与压力事件勘误

H2 的 A4 最大回撤中，GLD、TLT、DBC 的累计损失贡献分别约 6.32、3.02、2.36 个百分点。H3 的股票组在 221 个不重叠观测上，210 日和 21 日估计的波动预测均方根误差分别为 11.40% 和 9.81%。以上仅限诊断。

H4 的原协议要求至少三组 20 日累计回报连续三日严格为负。GLD 在 2019-04-29 与 2019-05-28 的冻结收盘指数均为 1.8669653824481491，后一天的 20 日回报为零。该日只有两组下跌，2019-05-29 的单日事件 E42 不满足三日条件。以单一 ETF 的收盘指数比值判定涨跌，美债组按每日 60/40 组合收益复利。独立计算与归档仅差 E42 这一项。[原始事件记录](https://github.com/chengquansen-comments/Quant/blob/441161e9c7c8375a2c3b620117e539532224a9cb/reports/research/all-weather-excess-return/x2-feasibility/joint_risk_events.csv)

| 统计项 | 原归档 | 严格负收益复核 |
| --- | ---: | ---: |
| 合并压力事件 / A0 亏损事件 | 70 / 35 | 69 / 34 |
| 亏损覆盖年数 / 股债相关转正次数 | 15 / 14 | 15 / 14 |
| A4 有前后可比记录的事件数 | 69 | 68 |
| A4 恢复期相对事件前的平均股票资金变动 | −0.3969 个百分点 | −0.2938 个百分点 |

压力窗口属于事后解释，四组研究使用的信号、成交、净值均不依赖事件计数。H3 仍缺恢复规则增量证据，H4 的历史共跌现象仍成立。RR-5 只引用可复算的 A0、A2、SPY40 及其市场输入。任何后续压力事件分析须注明上述口径，保留原归档供对照。
