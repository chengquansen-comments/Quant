# BTC 周期风险与修复研究 · v3.0

本目录索引冻结的 M0–M1 研究、M2 数据准备及等预算配置实验。报告证据为 E2 已见历史，真正前瞻样本为 0。

- [下载交互式 HTML 报告](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/report.html?raw=true)。使用浏览器打开下载文件可切换期限、统计量、对照模型与资金情景。
- [下载完整产物与复算材料 ZIP](crypto-cycle-risk-recovery-v3.0.zip?raw=true)。解压后保留仓库相对路径。
- [发布文件清单及 SHA-256](publication_manifest.json) · [ZIP SHA-256](crypto-cycle-risk-recovery-v3.0.zip.sha256)

## 阅读顺序

- [研究账本](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/research_ledger.md) · [冻结协议](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/research_protocol.md) · [下一轮实验计划](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/next_stage.md)
- [Cowen 原文证据](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/cowen_evidence_registry.md) · [数据与可见性审计](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/data_audit.md) · [完整结果 JSON](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/results.json)
- [v3.0 原始研究索引](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/README.md) · [v2.0 继承证据](../../../data/local/market_research/crypto_position_trend_surface/v2.0-m012-20261210/ledger.md) · [v3.0 复算源代码](../../../tools/market/cycle_risk_recovery/run.py)

## 复算

从本交付分支的仓库根目录执行。若从 ZIP 解压，则将目录展开到 Quant 仓库根目录。准备 NumPy、pandas、DuckDB、PyArrow 和 Matplotlib。运行入口会核对 Git 中的源提交对象及冻结行情摘要。首次复算使用新目录，并按 v3.0 原始研究索引准备区块、原文和配置协议。完整数据中心审计复跑依赖其原有本地仓库。

```text
python -m tools.market.cycle_risk_recovery.run --run <new-run-dir>
python -m tools.market.cycle_risk_recovery.report --run <new-run-dir>
```

冻结原文提交 684ef04b0603795e9346810d1030267bbb66d239。发布保留原始 v3.0 文件 38 份的逐字节内容。

## v3.0 产物逐项索引

- [README.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/README.md)
- [artifact_hashes.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifact_hashes.json)
- [artifacts/btc_prices.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/btc_prices.json)
- [artifacts/causality_audit.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/causality_audit.md)
- [artifacts/data_audit/alfred_public_vintages.json.gz](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/data_audit/alfred_public_vintages.json.gz)
- [artifacts/data_audit/audit.py](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/data_audit/audit.py)
- [artifacts/halving-210000.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/halving-210000.json)
- [artifacts/halving-420000.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/halving-420000.json)
- [artifacts/halving-630000.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/halving-630000.json)
- [artifacts/halving-840000.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/halving-840000.json)
- [artifacts/halving_timeline.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/halving_timeline.json)
- [artifacts/protocol.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/artifacts/protocol.json)
- [baseline_registry.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/baseline_registry.json)
- [cowen_evidence_registry.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/cowen_evidence_registry.md)
- [data_audit.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/data_audit.md)
- [data_manifest.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/data_manifest.json)
- [decision_log.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/decision_log.md)
- [experiment_registry.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/experiment_registry.json)
- [experiments/allocation_methods.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/experiments/allocation_methods.md)
- [experiments/allocation_protocol.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/experiments/allocation_protocol.json)
- [factor_registry.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/factor_registry.json)
- [factors/BTC-REF.csv](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/factors/BTC-REF.csv)
- [factors/BTCUSDT.csv](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/factors/BTCUSDT.csv)
- [failure_registry.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/failure_registry.md)
- [figures/aligned_cycles.png](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/figures/aligned_cycles.png)
- [figures/capital_accumulation.png](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/figures/capital_accumulation.png)
- [figures/price_and_risk_band.png](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/figures/price_and_risk_band.png)
- [forward_validation/README.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/forward_validation/README.md)
- [hypothesis_registry.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/hypothesis_registry.json)
- [next_stage.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/next_stage.md)
- [report.html](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/report.html)
- [research_ledger.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/research_ledger.md)
- [research_protocol.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/research_protocol.md)
- [results.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/results.json)
- [sources/cowen1205.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/sources/cowen1205.md)
- [sources/cowen1207.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/sources/cowen1207.md)
- [sources/cowen1208.md](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/sources/cowen1208.md)
- [sources/source_manifest.json](../../../data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/sources/source_manifest.json)
