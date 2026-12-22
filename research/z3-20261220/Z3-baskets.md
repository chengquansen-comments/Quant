# HYPE 入篮前后分开评价 · 2026-12-23

[上轮完整组合和复现环境](Z3-H24.md) · [双成本交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z3-quality-segments_20261223.html) · [50 项分段明细](data/local/soxs_template/research/z3-quality-segments_20261223/report.md)

正式 Z3.73-20，固定 75000 USDT 执行规模，纽约共同收盘日级决策，08:00 北京时间模拟被动执行。加密分钟只判成交，V7 日收益代理。各段单算高水位，保持旧仓和资金路径。年化为复合收益指数年化，现金差为逐期损益合计。2025-09-05 收盘后首次按含 HYPE 的目标执行，入篮日收盘前收益归第一段。

|阶段|正式年化 / 回撤|H20 年化 / 回撤|H20 现金差主 / 压 U|撤最佳段主 / 压 U|
|---|---|---|---|---|
|无 HYPE · 982 期|174.08% / 24.96%|170.33% / 24.76%|−5097 / −4738|−6713 / −6346|
|有 HYPE · 326 期|478.52% / 23.69%|480.50% / 22.52%|+189 / +235|−67 / −58|

年化与回撤列为主成本。H20 负动量防守在后段的收益和回撤改善依赖 2026-07-09 至样本末这一整段，切回正式目标重放后回撤优势消失。按上轮正式库存起步，后段现金差 +180 / +225 U，和连续持有候选的口径分开。H20 切换版的 SOL 交易损益差 +265 U，HYPE −183 U，均未分摊资金费和手续费。

双成本年化不降且逐日回撤缩小的配置前段 0/50，后段 22/50。分段八块 PBO 诊断 72.86% 和 58.57%。后段仅 2 个 126 期及 1 个 252 期非重叠窗口，市场阶段和币篮同时变化。保留正式版和影子挂法，未获独立前瞻验证。

## 文件

在原工作区按前轮环境运行 `python -m tools.soxs_template.z3_quality_segments` 和 `python -m tools.soxs_template.z3_quality_segments_report`。沿用两轮已冻结的源账本、协议及原始输入，额外保存分期撤销路径。[哈希清单](manifest.json)

- [data/local/soxs_template/backtest_catalog/z3-quality-segments_20261223.binding.json](data/local/soxs_template/backtest_catalog/z3-quality-segments_20261223.binding.json)
- [data/local/soxs_template/backtest_catalog/z3-quality-segments_20261223.html](data/local/soxs_template/backtest_catalog/z3-quality-segments_20261223.html)
- [data/local/soxs_template/research/z3-quality-segments_20261223/ledger.json](data/local/soxs_template/research/z3-quality-segments_20261223/ledger.json)
- [data/local/soxs_template/research/z3-quality-segments_20261223/protocol.json](data/local/soxs_template/research/z3-quality-segments_20261223/protocol.json)
- [data/local/soxs_template/research/z3-quality-segments_20261223/report.md](data/local/soxs_template/research/z3-quality-segments_20261223/report.md)
- [data/local/soxs_template/research/z3-quality-segments_20261223/results.json](data/local/soxs_template/research/z3-quality-segments_20261223/results.json)
- [tools/soxs_template/z3_quality_segments.py](tools/soxs_template/z3_quality_segments.py)
- [tools/soxs_template/z3_quality_segments_report.py](tools/soxs_template/z3_quality_segments_report.py)