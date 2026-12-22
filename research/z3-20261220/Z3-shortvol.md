# Z3.V01—07 · 允许等价差时的挂单策略

[交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z3-shortvol_20261223.html) · [全组合](data/local/soxs_template/research/z3-shortvol-r2_20261223/report.md) · [与影子版分段对照](data/local/soxs_template/research/z3-shortvol-check_20261223/report.md)

2021-10-06 至 2026-12-22，纽约共同收盘日级决策，固定 7.5 万 USDT 执行规模。V7 日收益代理不变。首挂北京 08:00，最长 24 小时，库存与余量按模拟成交更新，下一轮重新净额，禁止把当日成交率作为选优目标。手续费 10 / 30 bp，分钟严格穿价及对手量限制。并非交易建议或实盘成交记录。

|主成本相对 Z3.84|无 HYPE 现金差 U|有 HYPE 现金差 U|全期差 U|全期撤最佳段|
|---|---:|---:|---:|---:|
|V01 三日乘 20%|−213|+581|+367|−642|
|V03 一日乘 20%，开盘 0.5%|−238|+606|+368|−285|
|V01 三日乘 30%|−9630|+1075|−8554|−10640|
|V05 一日乘 30%，跨日限买价|−27522|+191|−27332|−29169|

- 2025-09-05 纽约共同收盘分界。短期波动率用完整日高低价的对数振幅均方根除 √(4 ln 2)。V01 开盘按同锚和同偏离重报余量。V03 开盘偏离回到 0.5%。卖出走 Z3.84。报价策略完整定义见协议。
- 中心系数 30%，20% 档为事后关注的邻档。全期仅两个配置在主压现金表现均胜影子，撤最佳段均落后。新增 21 配置全期八块 PBO 67.14%，有 HYPE 31.43%，累计可还原历史族八块截尾 21.43%。保留原价与影子，不晋级。
- 在本地冻结研究环境依次运行 `python -m tools.soxs_template.模块名`，模块为 z3_shortvol、z3_shortvol_audit_r2、z3_shortvol_check、z3_shortvol_report。首次审计因日期长度错配中断，原脚本及 failed_run.json 随附，重放时保留该记录和首轮协议。运行依赖本地冻结分钟行情及历史输入。未提供原始行情与账户数据。[校验清单](manifest.json)

- [data/local/soxs_template/backtest_catalog/z3-shortvol_20261223.binding.json](data/local/soxs_template/backtest_catalog/z3-shortvol_20261223.binding.json)
- [data/local/soxs_template/backtest_catalog/z3-shortvol_20261223.html](data/local/soxs_template/backtest_catalog/z3-shortvol_20261223.html)
- [data/local/soxs_template/research/z3-shortvol-check_20261223/ledger.json](data/local/soxs_template/research/z3-shortvol-check_20261223/ledger.json)
- [data/local/soxs_template/research/z3-shortvol-check_20261223/protocol.json](data/local/soxs_template/research/z3-shortvol-check_20261223/protocol.json)
- [data/local/soxs_template/research/z3-shortvol-check_20261223/report.md](data/local/soxs_template/research/z3-shortvol-check_20261223/report.md)
- [data/local/soxs_template/research/z3-shortvol-check_20261223/results.json](data/local/soxs_template/research/z3-shortvol-check_20261223/results.json)
- [data/local/soxs_template/research/z3-shortvol-r2_20261223/ledger.json](data/local/soxs_template/research/z3-shortvol-r2_20261223/ledger.json)
- [data/local/soxs_template/research/z3-shortvol-r2_20261223/protocol.json](data/local/soxs_template/research/z3-shortvol-r2_20261223/protocol.json)
- [data/local/soxs_template/research/z3-shortvol-r2_20261223/report.md](data/local/soxs_template/research/z3-shortvol-r2_20261223/report.md)
- [data/local/soxs_template/research/z3-shortvol-r2_20261223/results.json](data/local/soxs_template/research/z3-shortvol-r2_20261223/results.json)
- [data/local/soxs_template/research/z3-shortvol_20261223/failed_run.json](data/local/soxs_template/research/z3-shortvol_20261223/failed_run.json)
- [data/local/soxs_template/research/z3-shortvol_20261223/protocol.json](data/local/soxs_template/research/z3-shortvol_20261223/protocol.json)
- [data/local/soxs_template/research/z3-shortvol_20261223/target.json](data/local/soxs_template/research/z3-shortvol_20261223/target.json)
- [tools/soxs_template/z3_shortvol.py](tools/soxs_template/z3_shortvol.py)
- [tools/soxs_template/z3_shortvol_audit.py](tools/soxs_template/z3_shortvol_audit.py)
- [tools/soxs_template/z3_shortvol_audit_r2.py](tools/soxs_template/z3_shortvol_audit_r2.py)
- [tools/soxs_template/z3_shortvol_check.py](tools/soxs_template/z3_shortvol_check.py)
- [tools/soxs_template/z3_shortvol_report.py](tools/soxs_template/z3_shortvol_report.py)