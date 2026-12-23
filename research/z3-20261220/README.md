# [V57 至 V59 清仓执行与残余风险](Z3-V57.md)

# [V41 至 V56 北京早八动态偏离](Z3-V41.md)

# [美股收盘后首挂与北京 08 时比较](Z3-V35.md)

# [V18 已由用户指定为正式只读加密报价参考](Z3-official-V18.md)

# [V29 至 V34 周末挂单和执行风险](Z3-V29.md)

# [V25 到 V28 恢复挂单研究](Z3-V25.md)

# [V18 首建等待收益分解](Z3-V18.md)

# [V08 到 V21 首次建仓与主动加仓](Z3-priority.md)

# [短期波动率挂单及跨日归因](Z3-shortvol.md)

# [同窗双币和三币](Z3-two-coin.md)

# [H15 至 H24 · 分篮子比较](Z3-baskets.md)

# [H15 至 H24 · 趋势质量与风险预算](Z3-H24.md)

# [H08 至 H14 · 同额追加与下行风险研究](Z3-H10.md)

# [最新 HYPE 与波动率配额研究](Z3-H.md)

# [最新影子稳健性研究](Z3-95.md)

# [最新执行比较 Z3.94](Z3-94.md)

# Z3.73-20 研究续接 · 2026-12-20

请从这里继续 QuantSaaS 加密与半导体组合研究。仅限离线研究与只读检阅。用户已人工指定 **Z3.73-20@0.1.0** 为默认正式检阅策略，原 Z2 v1.3.0 保留为对照及回退。此前报告中的“候选”“保留 Z2”是当时的研究结论。晋升没有改变统计结论，未通过全部抗过拟合要求，未开启交易或 SaaS 自动运行。

## 最新更新

[Z3.84 正式影子候选、双报价与低频保险](Z3-84-shadow.md) · 未修改正式执行。

[Z3.87—89 减仓原因与前三段反证](Z3-87.md) · 未修改正式执行。

[Z3.84—86 连续减仓失败与前三段反证](Z3-85.md) · 未修改正式执行。

[Z3.82 / Z3.83 未成交机会成本及报价验证](Z3-83.md) · 截至 2026-12-18，仍按原正式规则。

[Z3.80 / Z3.81 全历史复利与固定执行规模研究](Z3-80.md) · 最新共同收盘 2026-12-18。

[Z3.78 / Z3.79 同期篮子与成交容量研究已完成](Z3-79.md)。下一步验证真实执行容量。

## 入口

- [正式指针](data/local/soxs_template/research_champions/active_z3.json) · [正式定义及证据摘要](data/local/soxs_template/research_champions/Z3.73-20-v0.1.0.json) · [只读代码](tools/soxs_template/z3_official.py) · [Z2 对照](data/local/soxs_template/research_champions/Z2-v1.3.0.json)
- [Z3.77 综合报告（下载后打开 HTML）](data/local/soxs_template/backtest_catalog/z3-factorial-77_20261220.html) · [35 条路径](data/local/soxs_template/research/z3-factorial-77_20261220/report.md) · [稳健性](data/local/soxs_template/research/z3-factorial-77-audit_20261220/report.md) · [两段结果及 Shapley](data/local/soxs_template/research/z3-factorial-77-audit_20261220/ledger.json)
- [Z3.77 冻结协议](data/local/soxs_template/research/z3-factorial-77_20261220/protocol.json) · [复利账本和目标](data/local/soxs_template/research/z3-factorial-77_20261220/ledger.json) · [回测](tools/soxs_template/z3_factorial77.py) · [审计](tools/soxs_template/z3_factorial77_audit.py) · [Z3.62.2 成交引擎](tools/soxs_template/z3_short_lots.py)
- [Z3.73—76 预算](data/local/soxs_template/backtest_catalog/z3-marginal-budget_20261220.html) · [分档胜率及盈亏比](data/local/soxs_template/research/z3-marginal-attribution_20261220/report.md) · [起点敏感性](data/local/soxs_template/research/z3-marginal-offsets_20261220/report.md)
- [Z3.69—72 重复减仓](data/local/soxs_template/backtest_catalog/z3-budget-overlap_20261220.html) · [Z3.66—68 突跌](data/local/soxs_template/backtest_catalog/z3-budget-shocks_20261220.html) · [无独立 BTC 空头版](data/local/soxs_template/research/z3-no-short-gate_20261220/report.md)
- [全部研究目录](data/local/soxs_template/research) · [源码](tools/soxs_template) · [校验清单](manifest.json)

## 已确认的基线

252 日倒波动预热，保留 Z2 底层保护、1.05 倍放大、加密趋势配额 30%、分档保证金保护。独立 BTC 空头关闭，原生 BTC 多头和 V7 做空仍保留。加密 21/252 期下行波动决定原始 0.4～1.6 倍预算，每日最多变化 0.05，递推后应用上限 1.2，内部状态不截断。纽约共同收盘日级决策，预算下一轮生效。北京 08:00 被动报价，分钟只模拟成交和风险，小时线不定买卖点。

2021-10-06 至 2026-12-10，10 万 USDT 连续复利。主／压成本为 10／30 基点。加密模拟分钟成交，长窗 V7 用冻结日收益代理。下表为年化及自然日最大回撤，Calmar 另按共同收盘计算。

|版本|年化主／压|最大回撤主／压|
|---|---|---|
|Z2|184.67%／163.47%|31.61%／32.44%|
|Z3.51 无空头|217.31%／192.27%|28.41%／32.89%|
|Z3.73-10|206.56%／184.56%|26.68%／27.34%|
|Z3.73-20|209.42%／186.59%|26.75%／27.99%|

下行减仓贡献最稳定，放大提高收益也加深回撤。20 版未稳定胜过 10 版。取消保证金保护使主成本极端冲击下保证金不足日从 1 增至 33，系模拟情景。93 组八块 PBO 80%，搜索族仍不完整，独立前瞻待积累。仓位信号另补录至纽约 12 月 18 日，仅作状态续接，不得视为实时持仓或独立验证。

## 下一步给 ChatGPT

以下为已完成的 Z3.78 和 Z3.79 初始研究任务。在 2025-09-05 首次实际入篮后的同一期间，分别从底层重建含 HYPE 和无 HYPE 的目标、趋势、波动、配额与执行，对比 0、10、20、60% 额外上限，区分市场状态与篮子效应。8 月 1 日是价格可见日，仅用作敏感性。后段仅 318 个收益，不能当成充足独立样本。重点寻找大幅增量，避免继续微调阈值。未授权切换或交易。

新试验先编号并冻结。采用 [共同审计](tools/soxs_template/z2_robustness.py)，双成本、等平均敞口、延迟一日、最佳事件撤销、扩展训练、分阶段与独立前瞻。126/252 非重叠首尾胜率各至少 60%，各至少四窗，PBO ≤20%，DSR ≥95%，最大／前三正贡献 ≤30%／60%，邻档通过率 ≥70%。稀疏信号分步调整，不把已见历史追认为样本外。

## 离线核验

以本目录为工作目录，运行 `python verify.py`，仅需 Python 3.10+ 标准库，可验证证据摘要并从 35 条双成本净值重算年化和回撤。项目 Python 环境可运行 `python -B -m tools.soxs_template.z3_official` 校验只读状态。不要运行 promote 或覆盖冻结输出。源码快照保留依赖，移除了本机附件路径。未附实盘账户、凭据、订单、原始分钟行情库及全部早期研究依赖，不能仅凭此包从原始行情重跑所有回测。
