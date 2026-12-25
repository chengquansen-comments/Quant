# 195＋第三仓 351＋加密 355 · J01 抗过拟合

[交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness.html) · [完整版本与指标](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/report.md) · [研究状态](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/state.json) · [第一轮审计](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/summary.csv) · [第二轮审计](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/summary.csv) · [原 J01](README.md)

2021-10-06 至 2026-12-10，10 万 USDT 持续复利。主压单边 10 / 30 基点。加密 355 动态 25 日及 345 报价全部保持原样，分配端测试平分、折中、连续逆波动、未退出库存、单仓剔除与子仓本金上限。保留 12 / 15 / 18 个倍率点的全部结果。Z3 正式版和交易授权均不变。

|方案|主压年化|主压逐日回撤|相对 195＋355 前三段正贡献占比|换仓受阻压力回撤|
|---|---:|---:|---:|---:|
|J01|276.22% / 243.65%|22.38% / 23.55%|65.47% / 63.30%|35.75%|
|J10 旧仓限制|275.30% / 242.75%|22.55% / 24.02%|63.39% / 60.49%|35.20%|
|J11 平分加旧仓限制|273.82% / 240.99%|22.86% / 24.59%|46.54% / 43.71%|36.78%|
|J14 子仓本金上限|271.63% / 239.68%|22.47% / 23.96%|54.22% / 51.12%|36.35%|

J11 主成本 126 期相对 195＋355 的正倒排均为 7/10，合并相邻第 5、6 组后前三仍低于 60%。但 252 期倒排仅 2/5，压力成本深回撤时间增至 106 天，J01 为 77 天。直接相对 J01 做等平均敞口匹配，J11 终值落后 4.21% / 4.57%。两轮合并新族 8 块 PBO 为 52.86%，超过门槛。未发现整体可替换 J01 的版本。年度和移动起点及 5000 次配对区块重抽为历史诊断，独立前瞻为零。

## 复核

在本目录执行 [verify_robust.py](verify_robust.py) 可用 NumPy 独立复核路径、分腿损益、原生重开账、预留守恒和[文件摘要](manifest.json)。完整回放需要原工作区冻结行情、依赖的前序工具和账本。按顺序用 `python -B -m tools.soxs_template.模块名` 运行 z8_jrob_run、z8_jrob_checks、z8_jrob_history、z8_jrob_native、z8_jrob_audit；接着运行 z8_jrob_cap_run、z8_jrob_cap_checks、z8_jrob_cap_history、z8_jrob_cap_native、z8_jrob_audit cap，最后 z8_jrob_offsets 和 z8_jrob_report。完整模拟仅在本地工作区重建，未携带实盘私有记录。

## 文件清单

- [data/local/soxs_template/backtest_catalog/z8-jrob07-11-audit_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-11-audit_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-11-check_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-11-check_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-11-history_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-11-history_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-11-native_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-11-native_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-11_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-11_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness.binding.json](data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness.html](data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness.html)
- [data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob07-14-offsets_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob12-14-audit_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob12-14-audit_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob12-14-check_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob12-14-check_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob12-14-history_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob12-14-history_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob12-14-native_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob12-14-native_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jrob12-14_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jrob12-14_20261225/backtest_record.json)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/credit.csv](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/credit.csv)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/replacements.csv](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/replacements.csv)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/results.json](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/summary.csv](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/summary.csv)
- [data/local/soxs_template/research/z8-jrob07-11-audit_20261225/year.csv](data/local/soxs_template/research/z8-jrob07-11-audit_20261225/year.csv)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/contrast.csv](data/local/soxs_template/research/z8-jrob07-11-check_20261225/contrast.csv)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/contrast.npz](data/local/soxs_template/research/z8-jrob07-11-check_20261225/contrast.npz)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/events.csv](data/local/soxs_template/research/z8-jrob07-11-check_20261225/events.csv)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/plans.json](data/local/soxs_template/research/z8-jrob07-11-check_20261225/plans.json)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-11-check_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-11-check_20261225/results.json](data/local/soxs_template/research/z8-jrob07-11-check_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-11-history_20261225/history.csv](data/local/soxs_template/research/z8-jrob07-11-history_20261225/history.csv)
- [data/local/soxs_template/research/z8-jrob07-11-history_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-11-history_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-11-history_20261225/results.json](data/local/soxs_template/research/z8-jrob07-11-history_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-11-native_20261225/native.csv](data/local/soxs_template/research/z8-jrob07-11-native_20261225/native.csv)
- [data/local/soxs_template/research/z8-jrob07-11-native_20261225/native.npz](data/local/soxs_template/research/z8-jrob07-11-native_20261225/native.npz)
- [data/local/soxs_template/research/z8-jrob07-11-native_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-11-native_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-11-native_20261225/results.json](data/local/soxs_template/research/z8-jrob07-11-native_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-11_20261225/ledger.csv](data/local/soxs_template/research/z8-jrob07-11_20261225/ledger.csv)
- [data/local/soxs_template/research/z8-jrob07-11_20261225/metrics.csv](data/local/soxs_template/research/z8-jrob07-11_20261225/metrics.csv)
- [data/local/soxs_template/research/z8-jrob07-11_20261225/paths.npz](data/local/soxs_template/research/z8-jrob07-11_20261225/paths.npz)
- [data/local/soxs_template/research/z8-jrob07-11_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-11_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-11_20261225/results.json](data/local/soxs_template/research/z8-jrob07-11_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/moving.csv](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/moving.csv)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/paired.csv](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/paired.csv)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/protocol.json](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/report.md](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/report.md)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/results.json](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/state.json](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/state.json)
- [data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/summary.csv](data/local/soxs_template/research/z8-jrob07-14-offsets_20261225/summary.csv)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/credit.csv](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/credit.csv)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/protocol.json](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/replacements.csv](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/replacements.csv)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/results.json](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/summary.csv](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/summary.csv)
- [data/local/soxs_template/research/z8-jrob12-14-audit_20261225/year.csv](data/local/soxs_template/research/z8-jrob12-14-audit_20261225/year.csv)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/contrast.csv](data/local/soxs_template/research/z8-jrob12-14-check_20261225/contrast.csv)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/contrast.npz](data/local/soxs_template/research/z8-jrob12-14-check_20261225/contrast.npz)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/events.csv](data/local/soxs_template/research/z8-jrob12-14-check_20261225/events.csv)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/plans.json](data/local/soxs_template/research/z8-jrob12-14-check_20261225/plans.json)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/protocol.json](data/local/soxs_template/research/z8-jrob12-14-check_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob12-14-check_20261225/results.json](data/local/soxs_template/research/z8-jrob12-14-check_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob12-14-history_20261225/history.csv](data/local/soxs_template/research/z8-jrob12-14-history_20261225/history.csv)
- [data/local/soxs_template/research/z8-jrob12-14-history_20261225/protocol.json](data/local/soxs_template/research/z8-jrob12-14-history_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob12-14-history_20261225/results.json](data/local/soxs_template/research/z8-jrob12-14-history_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob12-14-native_20261225/native.csv](data/local/soxs_template/research/z8-jrob12-14-native_20261225/native.csv)
- [data/local/soxs_template/research/z8-jrob12-14-native_20261225/native.npz](data/local/soxs_template/research/z8-jrob12-14-native_20261225/native.npz)
- [data/local/soxs_template/research/z8-jrob12-14-native_20261225/protocol.json](data/local/soxs_template/research/z8-jrob12-14-native_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob12-14-native_20261225/results.json](data/local/soxs_template/research/z8-jrob12-14-native_20261225/results.json)
- [data/local/soxs_template/research/z8-jrob12-14_20261225/ledger.csv](data/local/soxs_template/research/z8-jrob12-14_20261225/ledger.csv)
- [data/local/soxs_template/research/z8-jrob12-14_20261225/metrics.csv](data/local/soxs_template/research/z8-jrob12-14_20261225/metrics.csv)
- [data/local/soxs_template/research/z8-jrob12-14_20261225/paths.npz](data/local/soxs_template/research/z8-jrob12-14_20261225/paths.npz)
- [data/local/soxs_template/research/z8-jrob12-14_20261225/protocol.json](data/local/soxs_template/research/z8-jrob12-14_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jrob12-14_20261225/results.json](data/local/soxs_template/research/z8-jrob12-14_20261225/results.json)
- [tools/soxs_template/z8_jrob_audit.py](tools/soxs_template/z8_jrob_audit.py)
- [tools/soxs_template/z8_jrob_cap_checks.py](tools/soxs_template/z8_jrob_cap_checks.py)
- [tools/soxs_template/z8_jrob_cap_history.py](tools/soxs_template/z8_jrob_cap_history.py)
- [tools/soxs_template/z8_jrob_cap_native.py](tools/soxs_template/z8_jrob_cap_native.py)
- [tools/soxs_template/z8_jrob_cap_run.py](tools/soxs_template/z8_jrob_cap_run.py)
- [tools/soxs_template/z8_jrob_checks.py](tools/soxs_template/z8_jrob_checks.py)
- [tools/soxs_template/z8_jrob_history.py](tools/soxs_template/z8_jrob_history.py)
- [tools/soxs_template/z8_jrob_native.py](tools/soxs_template/z8_jrob_native.py)
- [tools/soxs_template/z8_jrob_offsets.py](tools/soxs_template/z8_jrob_offsets.py)
- [tools/soxs_template/z8_jrob_report.py](tools/soxs_template/z8_jrob_report.py)
- [tools/soxs_template/z8_jrob_run.py](tools/soxs_template/z8_jrob_run.py)