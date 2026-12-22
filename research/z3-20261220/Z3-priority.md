# 首次建仓和主动加仓如何区别报价

[交互报告 · 下载后打开](data/local/soxs_template/backtest_catalog/z3-priority-check_20261223.html) · [首轮](data/local/soxs_template/research/z3-buypriority-r2_20261223/report.md) · [反向实验](data/local/soxs_template/research/z3-priorityflip_20261223/report.md) · [逐币与双币反证](data/local/soxs_template/research/z3-priority-check_20261223/report.md) · [前轮研究](Z3-shortvol.md)

正式 Z3.73-20 与影子 Z3.84 均未修改。2021-10-06 至 2026-12-22，按 75000 U 固定执行规模，以净收益指数计算年化，以逐日估值计算回撤。纽约共同收盘日级决策，北京 08 时挂单，美股开盘余量重报，模拟单最长 24 小时。V7 采用日收益代理。分钟仅判加密成交，首尾分钟排除，严格整分钟穿价。费用 10 / 30 基点，参与上限 1% / 0.5%。未复原交易所队列。

- 首轮 V10 首建快、已有仓慢，主成本相对影子少赚 18356 U。反向实验 V18-u50 在空仓时按三日波动率乘 30% 等回落，已有仓且日目标上调时把买价向被动边界靠近 50%。漂移买入与卖出沿用影子。各自只看当前模拟库存。
- 主成本全期年化由 248.26% 到 258.72%，回撤由 24.38% 到 24.44%，现金净差 +12430 U。入篮前 982 期 +8401 U，2025-09-05 收盘后 326 期 +4030 U。若只从分界点开始用 V18，后段为 +3988 U。同期虚拟双币也改善 +2379 U。
- 全期撤前三组后仍 +2664 / +2141 U，但只看入篮后才启用时前三正段贡献约 99%。压力成本下一轮延迟的 Calmar 低于影子。后续优先前瞻双轨模拟、核对触发时点与真实排队差异。两轮皆已见历史。第二轮八块 PBO 35.71%，累计可还原历史族截尾 8.57%，标准审计仍缺完整历史试验与独立前瞻。不得自动晋升。

## 复核方式

执行 [verify_priority.py](verify_priority.py) 可离线核对两轮分段现金、分币归因与 [摘要清单](manifest.json)。完整重放依赖原本地冻结行情与历史配置。按顺序执行 `python -m tools.soxs_template.模块名`，模块依次为 z3_buypriority、z3_buypriority_audit_r2、z3_priorityflip、z3_priorityflip_audit、z3_priority_check 和 z3_priority_report。首轮审计因影子路径加载顺序中断，原审计脚本仅归档，保留原始 failed_run.json 以绑定复跑。初步分类预览曾错用下一期，冻结试验与报告均使用提交时可见的当期权重。没有上传实盘私有记录或底层分钟行情。

- [data/local/soxs_template/backtest_catalog/z3-priority-check_20261223.binding.json](data/local/soxs_template/backtest_catalog/z3-priority-check_20261223.binding.json)
- [data/local/soxs_template/backtest_catalog/z3-priority-check_20261223.html](data/local/soxs_template/backtest_catalog/z3-priority-check_20261223.html)
- [data/local/soxs_template/research/z3-buypriority-r2_20261223/ledger.json](data/local/soxs_template/research/z3-buypriority-r2_20261223/ledger.json)
- [data/local/soxs_template/research/z3-buypriority-r2_20261223/protocol.json](data/local/soxs_template/research/z3-buypriority-r2_20261223/protocol.json)
- [data/local/soxs_template/research/z3-buypriority-r2_20261223/report.md](data/local/soxs_template/research/z3-buypriority-r2_20261223/report.md)
- [data/local/soxs_template/research/z3-buypriority-r2_20261223/results.json](data/local/soxs_template/research/z3-buypriority-r2_20261223/results.json)
- [data/local/soxs_template/research/z3-buypriority_20261223/failed_run.json](data/local/soxs_template/research/z3-buypriority_20261223/failed_run.json)
- [data/local/soxs_template/research/z3-buypriority_20261223/protocol.json](data/local/soxs_template/research/z3-buypriority_20261223/protocol.json)
- [data/local/soxs_template/research/z3-buypriority_20261223/target.json](data/local/soxs_template/research/z3-buypriority_20261223/target.json)
- [data/local/soxs_template/research/z3-priority-check_20261223/ledger.json](data/local/soxs_template/research/z3-priority-check_20261223/ledger.json)
- [data/local/soxs_template/research/z3-priority-check_20261223/protocol.json](data/local/soxs_template/research/z3-priority-check_20261223/protocol.json)
- [data/local/soxs_template/research/z3-priority-check_20261223/report.md](data/local/soxs_template/research/z3-priority-check_20261223/report.md)
- [data/local/soxs_template/research/z3-priority-check_20261223/results.json](data/local/soxs_template/research/z3-priority-check_20261223/results.json)
- [data/local/soxs_template/research/z3-priorityflip_20261223/ledger.json](data/local/soxs_template/research/z3-priorityflip_20261223/ledger.json)
- [data/local/soxs_template/research/z3-priorityflip_20261223/protocol.json](data/local/soxs_template/research/z3-priorityflip_20261223/protocol.json)
- [data/local/soxs_template/research/z3-priorityflip_20261223/report.md](data/local/soxs_template/research/z3-priorityflip_20261223/report.md)
- [data/local/soxs_template/research/z3-priorityflip_20261223/results.json](data/local/soxs_template/research/z3-priorityflip_20261223/results.json)
- [data/local/soxs_template/research/z3-priorityflip_20261223/target.json](data/local/soxs_template/research/z3-priorityflip_20261223/target.json)
- [tools/soxs_template/z3_buypriority.py](tools/soxs_template/z3_buypriority.py)
- [tools/soxs_template/z3_buypriority_audit.py](tools/soxs_template/z3_buypriority_audit.py)
- [tools/soxs_template/z3_buypriority_audit_r2.py](tools/soxs_template/z3_buypriority_audit_r2.py)
- [tools/soxs_template/z3_priority_check.py](tools/soxs_template/z3_priority_check.py)
- [tools/soxs_template/z3_priority_report.py](tools/soxs_template/z3_priority_report.py)
- [tools/soxs_template/z3_priorityflip.py](tools/soxs_template/z3_priorityflip.py)
- [tools/soxs_template/z3_priorityflip_audit.py](tools/soxs_template/z3_priorityflip_audit.py)