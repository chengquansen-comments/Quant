# [WX33—WX34　扩张与利润留存](Z8-WX33-34.md)

# [WX29—WX32　J01 完整组合回放](Z8-WX29-32.md)

# [WX27 与 WX28　等额成交与趋势修复](Z8-WX27-28.md)

# [WX26 五行与量价](Z8-WX26.md)

# [WX25　五行流转与多周期势能](Z8-WX25.md)

# [WX24　三项联合回测](Z8-WX24.md)

# [WX22—WX23　V7 的方向、杠杆与利润回吐](Z8-WX22-23.md)

# [WX21　从回撤倒查周期预警](Z8-WX21.md)

# [WX20　周月趋势仍强，日线转弱之后](Z8-WX20.md)

# [WX18—WX19　三仓五行与跨资产接续](Z8-WX18.md)

# [WX15—WX17　五行流转、周期与势能](Z8-WX15.md)

# [WX13 与 WX14　多币同步下跌与联合退出](Z8-WX14.md)

# [WX11 与 WX12　风险恶化速度与退出损失](Z8-WX12.md)

# [WX09 与 WX10　跨日库存与连续放行](Z8-WX10.md)

# [WX07 与 WX08　J01 存量风险与换仓放行](Z8-WX08.md)

# [WX06　J01 退出、积压与资金回收](Z8-WX06.md)

# [WX01–05 五行、周期与势能评价体系及重评](Z8-WX01.md)

# [JF33–38 主动买卖差、承接、抛压和回补](Z8-JF38.md)

# [JF29–32 新增力量、成交量与止跌辨识](Z8-JF32.md)

# [JF21–23 推进效率与五行状态](Z8-JF23.md)

# [JD01–05 / JH01–05 双均线背离与 HYPE 风险研究](Z8-JD05.md)

# [JT01–08 波动率比、趋势增强与暂停调拨](Z8-JT08.md)

# [JV05–12 上行配额、下行敞口与分步调拨](Z8-JV12.md)

# [JV01–04 单边倒波动率检验](Z8-JV04.md)

# [J48–J54 五行分步减仓和回补](Z8-J54.md)

# [J38–J47 五行与周期研究](Z8-J47.md)

# [J37 五行相生相克与持仓修复](Z8-J37.md)

# [J32 至 J36 趋势、增强、风险和现金管理](Z8-J36.md)

# [J01 交易策略说明](J01-guide.md)

# [J01 已由用户指定为正式只读组合](J01-official.md)

# [J30 与 J31 固定执行规模和成交分析](Z8-J31.md)

# [J26 至 J29 双币对照与 SOL 减仓检验](Z8-J29.md)

# [J22 至 J25 同向敞口、快速回补与 SOL 检验](Z8-J24.md)

# [J21 逐次回撤与恢复归因](Z8-J21.md)

# [J18 至 J20 下行风险与转配](Z8-J20.md)

# [J15 至 J17 集中度与风险检验](Z8-J17.md)

# [J01 跨资产检验、早期市场与独立前瞻](Z8-forward.md)

# [J01 抗过拟合复核与 J07 至 J14 比较](Z8-robust.md)

# Z8.J01 · 195＋第三仓 351＋加密 355

[交互报告 · 下载后打开](data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/J01.html) · [组合配置](data/local/soxs_template/research/z8-jmix195-audit_20261225/J01.json) · [版本与指标表](data/local/soxs_template/research/z8-jmix195-audit_20261225/report.md) · [稳健性](data/local/soxs_template/research/z8-jmix195-audit_20261225/summary.csv) · [原生合约](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/native.csv)

主方案 Z8.J01-vote-style25@0.1.0。底仓是无 BRK、空余保留现金的 195，报价对照使用 Z8.259-V18。第三仓沿用 Z8.351-vote，仅在第三仓无库存、无新增空间时按 63/126/252 日投票给两核心分配增强。加密用 Z8.355-style-fast-center25 的 314 许可、332 转配和 345 首挂。旧的同号加密 351-mean 仅为早期歧义时跑过的独立对照，J01 不加载它的交易目标。J02/J03 不是本次建议，不进入 J01 的择时验证，搜索历史仍保留。

采用来源一致的 2021-10-06 至 2026-12-10 历史，10 万 U 单一账户持续复利。长期 V7 日收益代理及第三仓次开价成交，原生合约 2026-07-29 至 12-10 重新开账。复用冻结时钟，不回填 12 月 24 日的新时钟。主压单边 10/30 基点。

|组合|年化主 / 压|逐日回撤主 / 压|
|---|---|---|
|195|242.83% / 212.97%|22.29% / 25.28%|
|195＋第三仓351|256.89% / 225.62%|22.30% / 25.74%|
|195＋加密355|260.35% / 228.37%|22.48% / 23.91%|
|联合|276.22% / 243.65%|22.38% / 23.55%|

相比 195＋加密 355，平均敞口配平的期末优势为 8.51% / 9.31%，实际撤回前三组仍有 8.75% / 9.02%。但主成本 126 期正排只赢五成，前三正贡献合计超过六成。延迟或换仓受阻时回撤恶化，原生短窗主成本 10 万 U 累计 48.41%，最大回撤 14.08%。研究观察，无独立前瞻，未改登记和委托。

## 复现与范围

[离线校验工具](verify_j01.py) 仅需 Python 和 NumPy，执行 `python verify_j01.py` 复核 [文件清单](manifest.json)、净值、逐腿损益、资金守恒与原生重开账。完整重新撮合依赖原项目中各前序实验、冻结行情、分钟缓存和本地版本。以 `python -B -m tools.soxs_template.模块名` 依次执行 z8_jmix_run、z8_jmix_check_r2、z8_jmix_history、z8_jmix_audit、z8_jmix_report。首版现金对照因与冻结预留不符而中止，失败记录和代码仅为审计留档。第二版在相同预留和倍率下重算核心成交。未上传私有账户数据或大体积原始行情。

## 文件索引

- [data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/J01.binding.json](data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/J01.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/J01.html](data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/J01.html)
- [data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jmix195-audit_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jmix195-check-r2_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jmix195-check-r2_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jmix195-check_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jmix195-check_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jmix195-history_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jmix195-history_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jmix195_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jmix195_20261225/backtest_record.json)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/J01.json](data/local/soxs_template/research/z8-jmix195-audit_20261225/J01.json)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/credit.csv](data/local/soxs_template/research/z8-jmix195-audit_20261225/credit.csv)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/protocol.json](data/local/soxs_template/research/z8-jmix195-audit_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/replacements.csv](data/local/soxs_template/research/z8-jmix195-audit_20261225/replacements.csv)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/report.md](data/local/soxs_template/research/z8-jmix195-audit_20261225/report.md)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/results.json](data/local/soxs_template/research/z8-jmix195-audit_20261225/results.json)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/summary.csv](data/local/soxs_template/research/z8-jmix195-audit_20261225/summary.csv)
- [data/local/soxs_template/research/z8-jmix195-audit_20261225/year.csv](data/local/soxs_template/research/z8-jmix195-audit_20261225/year.csv)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/contrast.csv](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/contrast.csv)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/contrast.npz](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/contrast.npz)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/events.csv](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/events.csv)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/native.csv](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/native.csv)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/native.npz](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/native.npz)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/plans.json](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/plans.json)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/protocol.json](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jmix195-check-r2_20261225/results.json](data/local/soxs_template/research/z8-jmix195-check-r2_20261225/results.json)
- [data/local/soxs_template/research/z8-jmix195-check_20261225/events.csv](data/local/soxs_template/research/z8-jmix195-check_20261225/events.csv)
- [data/local/soxs_template/research/z8-jmix195-check_20261225/failed_run.json](data/local/soxs_template/research/z8-jmix195-check_20261225/failed_run.json)
- [data/local/soxs_template/research/z8-jmix195-check_20261225/plans.json](data/local/soxs_template/research/z8-jmix195-check_20261225/plans.json)
- [data/local/soxs_template/research/z8-jmix195-check_20261225/protocol.json](data/local/soxs_template/research/z8-jmix195-check_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jmix195-history_20261225/history.csv](data/local/soxs_template/research/z8-jmix195-history_20261225/history.csv)
- [data/local/soxs_template/research/z8-jmix195-history_20261225/protocol.json](data/local/soxs_template/research/z8-jmix195-history_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jmix195-history_20261225/results.json](data/local/soxs_template/research/z8-jmix195-history_20261225/results.json)
- [data/local/soxs_template/research/z8-jmix195_20261225/ledger.csv](data/local/soxs_template/research/z8-jmix195_20261225/ledger.csv)
- [data/local/soxs_template/research/z8-jmix195_20261225/main_targets.npz](data/local/soxs_template/research/z8-jmix195_20261225/main_targets.npz)
- [data/local/soxs_template/research/z8-jmix195_20261225/metrics.csv](data/local/soxs_template/research/z8-jmix195_20261225/metrics.csv)
- [data/local/soxs_template/research/z8-jmix195_20261225/paths.npz](data/local/soxs_template/research/z8-jmix195_20261225/paths.npz)
- [data/local/soxs_template/research/z8-jmix195_20261225/protocol.json](data/local/soxs_template/research/z8-jmix195_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jmix195_20261225/results.json](data/local/soxs_template/research/z8-jmix195_20261225/results.json)
- [data/local/soxs_template/research/z8-jmix195_20261225/stress_targets.npz](data/local/soxs_template/research/z8-jmix195_20261225/stress_targets.npz)
- [tools/soxs_template/z8_jmix.py](tools/soxs_template/z8_jmix.py)
- [tools/soxs_template/z8_jmix_audit.py](tools/soxs_template/z8_jmix_audit.py)
- [tools/soxs_template/z8_jmix_check.py](tools/soxs_template/z8_jmix_check.py)
- [tools/soxs_template/z8_jmix_check_r2.py](tools/soxs_template/z8_jmix_check_r2.py)
- [tools/soxs_template/z8_jmix_history.py](tools/soxs_template/z8_jmix_history.py)
- [tools/soxs_template/z8_jmix_report.py](tools/soxs_template/z8_jmix_report.py)
- [tools/soxs_template/z8_jmix_run.py](tools/soxs_template/z8_jmix_run.py)
