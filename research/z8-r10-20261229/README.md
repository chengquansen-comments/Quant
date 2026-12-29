# R 十年回测与 JLR96 对照

[中文报告](data/local/soxs_template/research/z8-r10-audit_20261229/report.md) · [独立交互 HTML，下载后打开](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/R10.html) · [全指标](data/local/soxs_template/research/z8-r10-audit_20261229/metrics.csv) · [逐日组合账本](data/local/soxs_template/research/z8-r10-audit_20261229/ledger.csv) · [ETH 单币检查](data/local/soxs_template/research/z8-r10-audit_20261229/checks.csv) · [回撤归因](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/attribution.json)

2016-12-09 至 2026-12-10。2021 年前只有 ETH 可以持仓，BTC 仅作周期参照，原 ETH 额度不翻倍。主压中较低 Calmar 为 R 14.34、JLR96 14.53。前段使用研究代理并在 2021-10-06 按库存差额计费交接。早段不具备原生合约完整订单和资金费记录。十年模拟不能用于推算真实账户收益或强平概率。正式 R、JLR96 与其他策略均未改变。

## 复核入口

在本目录运行 `python -B verify.py` 可用标准库验证文件、十条公开逐日路径、单币约束与最大回撤归因。[首次正式登记](https://github.com/chengquansen-comments/Quant/blob/7cc4940cf22c83536d75df054f5940a0b994cae9/research/z8-jlc60-r-official-20261228/README.md)保留原历史口径。完整重算需要 Quant 主目录的冻结研究依赖及行情。公开包包含日级研究输入、上游摘要及获取脚本，原始供应商行情、完整工作区及私有账户资料均不随包交付。

在原 Quant 工作区按目录层级放入代码和冻结输入。使用 Python、NumPy 1.26.4 和 DuckDB，保留断言。下方顺序用于重建。原始输入脚本依赖本地 Coinbase BTC 小时档案、币安现货日线和第三仓历史，重新抓取前须对照原始摘要。上游原始源为 [Coinbase 历史蜡烛](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles) 与 Yahoo Finance 的四只标的日线。冻结输入已备齐时可直接校验。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_r10_source
python -B -m tools.soxs_template.z8_r10_prices
python -B -m tools.soxs_template.z8_r10_semi
python -B -m tools.soxs_template.z8_r10_delay
python -B -m tools.soxs_template.z8_r10_panel
python -B -m tools.soxs_template.z8_r10_run_r1
python -B -m tools.soxs_template.z8_r10_audit
python -B -m tools.soxs_template.z8_r10_report
```

保留原失败包 `z8-r10-book_20261229`。已修订入口 `z8_r10_run_r1` 读取原失败摘要并对未修改版本做逐数组回归。若要从零复现首次失败，先在原环境的新研究目录执行 `z8_r10_run`。阶段账本和全部路径均为历史模拟，未产生委托。研究状态见 [state.json](state.json)。

## 文件清单

- [data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/R10.binding.json](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/R10.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/R10.html](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/R10.html)
- [data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/attribution.json](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/attribution.json)
- [data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/backtest.html](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/backtest.html)
- [data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-r10-audit_20261229/backtest_record.json)
- [data/local/soxs_template/research/z8-r10-audit_20261229/annual.csv](data/local/soxs_template/research/z8-r10-audit_20261229/annual.csv)
- [data/local/soxs_template/research/z8-r10-audit_20261229/audit.json](data/local/soxs_template/research/z8-r10-audit_20261229/audit.json)
- [data/local/soxs_template/research/z8-r10-audit_20261229/checks.csv](data/local/soxs_template/research/z8-r10-audit_20261229/checks.csv)
- [data/local/soxs_template/research/z8-r10-audit_20261229/ledger.csv](data/local/soxs_template/research/z8-r10-audit_20261229/ledger.csv)
- [data/local/soxs_template/research/z8-r10-audit_20261229/main-curves.npz](data/local/soxs_template/research/z8-r10-audit_20261229/main-curves.npz)
- [data/local/soxs_template/research/z8-r10-audit_20261229/metrics.csv](data/local/soxs_template/research/z8-r10-audit_20261229/metrics.csv)
- [data/local/soxs_template/research/z8-r10-audit_20261229/protocol.json](data/local/soxs_template/research/z8-r10-audit_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-audit_20261229/report.md](data/local/soxs_template/research/z8-r10-audit_20261229/report.md)
- [data/local/soxs_template/research/z8-r10-audit_20261229/results.json](data/local/soxs_template/research/z8-r10-audit_20261229/results.json)
- [data/local/soxs_template/research/z8-r10-audit_20261229/stress-curves.npz](data/local/soxs_template/research/z8-r10-audit_20261229/stress-curves.npz)
- [data/local/soxs_template/research/z8-r10-audit_20261229/walk.csv](data/local/soxs_template/research/z8-r10-audit_20261229/walk.csv)
- [data/local/soxs_template/research/z8-r10-audit_20261229/windows.csv](data/local/soxs_template/research/z8-r10-audit_20261229/windows.csv)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/B-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/B-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/B-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/B-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/R-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/R-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/R-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/R-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rcash-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rcash-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rcash-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rcash-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/RdelayV-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/RdelayV-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/RdelayV-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/RdelayV-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rfull-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rfull-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rfull-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rfull-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhalf-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhalf-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhalf-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhalf-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhigh-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhigh-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhigh-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhigh-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhold-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhold-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhold-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rhold-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlag-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlag-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlag-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlag-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlow-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlow-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlow-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rlow-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rswap-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rswap-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rswap-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rswap-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rwait-main.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rwait-main.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/Rwait-stress.npz](data/local/soxs_template/research/z8-r10-book-r1_20261229/Rwait-stress.npz)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/protocol.json](data/local/soxs_template/research/z8-r10-book-r1_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-book-r1_20261229/results.json](data/local/soxs_template/research/z8-r10-book-r1_20261229/results.json)
- [data/local/soxs_template/research/z8-r10-book_20261229/R-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/R-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/R-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/R-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rcash-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rcash-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rcash-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rcash-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/RdelayV-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/RdelayV-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/RdelayV-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/RdelayV-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rfull-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rfull-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rfull-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rfull-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhalf-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhalf-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhalf-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhalf-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhigh-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhigh-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhigh-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhigh-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhold-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhold-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rhold-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rhold-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rlag-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rlag-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rlag-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rlag-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rlow-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rlow-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rlow-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rlow-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rwait-main.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rwait-main.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/Rwait-stress.npz](data/local/soxs_template/research/z8-r10-book_20261229/Rwait-stress.npz)
- [data/local/soxs_template/research/z8-r10-book_20261229/failed_run.json](data/local/soxs_template/research/z8-r10-book_20261229/failed_run.json)
- [data/local/soxs_template/research/z8-r10-book_20261229/protocol.json](data/local/soxs_template/research/z8-r10-book_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-delay_20261229/main-cool-late.npz](data/local/soxs_template/research/z8-r10-delay_20261229/main-cool-late.npz)
- [data/local/soxs_template/research/z8-r10-delay_20261229/protocol.json](data/local/soxs_template/research/z8-r10-delay_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-delay_20261229/results.json](data/local/soxs_template/research/z8-r10-delay_20261229/results.json)
- [data/local/soxs_template/research/z8-r10-delay_20261229/stress-cool-late.npz](data/local/soxs_template/research/z8-r10-delay_20261229/stress-cool-late.npz)
- [data/local/soxs_template/research/z8-r10-market_20261229/ETH.json](data/local/soxs_template/research/z8-r10-market_20261229/ETH.json)
- [data/local/soxs_template/research/z8-r10-market_20261229/funds.json](data/local/soxs_template/research/z8-r10-market_20261229/funds.json)
- [data/local/soxs_template/research/z8-r10-panel_20261229/market.npz](data/local/soxs_template/research/z8-r10-panel_20261229/market.npz)
- [data/local/soxs_template/research/z8-r10-panel_20261229/protocol.json](data/local/soxs_template/research/z8-r10-panel_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-panel_20261229/results.json](data/local/soxs_template/research/z8-r10-panel_20261229/results.json)
- [data/local/soxs_template/research/z8-r10-panel_20261229/signals.json](data/local/soxs_template/research/z8-r10-panel_20261229/signals.json)
- [data/local/soxs_template/research/z8-r10-semi_20261229/main-cool.npz](data/local/soxs_template/research/z8-r10-semi_20261229/main-cool.npz)
- [data/local/soxs_template/research/z8-r10-semi_20261229/main-exact.npz](data/local/soxs_template/research/z8-r10-semi_20261229/main-exact.npz)
- [data/local/soxs_template/research/z8-r10-semi_20261229/protocol.json](data/local/soxs_template/research/z8-r10-semi_20261229/protocol.json)
- [data/local/soxs_template/research/z8-r10-semi_20261229/results.json](data/local/soxs_template/research/z8-r10-semi_20261229/results.json)
- [data/local/soxs_template/research/z8-r10-semi_20261229/stress-cool.npz](data/local/soxs_template/research/z8-r10-semi_20261229/stress-cool.npz)
- [data/local/soxs_template/research/z8-r10-semi_20261229/stress-exact.npz](data/local/soxs_template/research/z8-r10-semi_20261229/stress-exact.npz)
- [state.json](state.json)
- [tools/soxs_template/z8_r10_audit.py](tools/soxs_template/z8_r10_audit.py)
- [tools/soxs_template/z8_r10_book.py](tools/soxs_template/z8_r10_book.py)
- [tools/soxs_template/z8_r10_book_r1.py](tools/soxs_template/z8_r10_book_r1.py)
- [tools/soxs_template/z8_r10_delay.py](tools/soxs_template/z8_r10_delay.py)
- [tools/soxs_template/z8_r10_panel.py](tools/soxs_template/z8_r10_panel.py)
- [tools/soxs_template/z8_r10_prices.py](tools/soxs_template/z8_r10_prices.py)
- [tools/soxs_template/z8_r10_report.py](tools/soxs_template/z8_r10_report.py)
- [tools/soxs_template/z8_r10_run.py](tools/soxs_template/z8_r10_run.py)
- [tools/soxs_template/z8_r10_run_r1.py](tools/soxs_template/z8_r10_run_r1.py)
- [tools/soxs_template/z8_r10_semi.py](tools/soxs_template/z8_r10_semi.py)
- [tools/soxs_template/z8_r10_source.py](tools/soxs_template/z8_r10_source.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
