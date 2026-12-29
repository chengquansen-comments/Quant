# Z8 三仓回测统一从 2021 年 5 月起算

只有半导体独立回测保留十年。加密单仓按自然日时，起点为 2021-05-01。美股及组合共同收盘的起点为 2021-05-03，首笔收益于 05-04 结算。半导体嵌入组合也按此窗口评价。时间规则适用于后续研究，历史报告保留。

[规则](workspace.md) · [双成本账本核验](data/local/soxs_template/research/z8-window-may_20261229/report.md) · [原始 R10 证据](https://github.com/chengquansen-comments/Quant/blob/d5327c78a9ceaa3daa3612fba244200adbd19661/research/z8-r10-20261229/README.md)

当前截点 2026-12-10，前 109 期为历史代理，后 1,300 期为原冻结路径。按原始日级决策时钟重新归一净值，未改变策略、库存或交易行为。后续数据更新时按同窗实际截止日计算期数。现有冻结研究脚本保留原参数，新研究入口可调用 z8_window.first_close 与 rebase。

按所列文件路径使用 Quant 研究环境。完整重算依赖原冻结归档。

```powershell
python -B -m unittest tools.soxs_template.test_z8_window
python -B -m tools.soxs_template.z8_window_may
```

## 文件列表

- [data/local/soxs_template/backtest_catalog/z8-window-may_20261229/backtest.html](data/local/soxs_template/backtest_catalog/z8-window-may_20261229/backtest.html)
- [data/local/soxs_template/backtest_catalog/z8-window-may_20261229/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-window-may_20261229/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-window-may_20261229/window.binding.json](data/local/soxs_template/backtest_catalog/z8-window-may_20261229/window.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-window-may_20261229/window.html](data/local/soxs_template/backtest_catalog/z8-window-may_20261229/window.html)
- [data/local/soxs_template/research/z8-window-may_20261229/ledger.csv](data/local/soxs_template/research/z8-window-may_20261229/ledger.csv)
- [data/local/soxs_template/research/z8-window-may_20261229/protocol.json](data/local/soxs_template/research/z8-window-may_20261229/protocol.json)
- [data/local/soxs_template/research/z8-window-may_20261229/report.md](data/local/soxs_template/research/z8-window-may_20261229/report.md)
- [data/local/soxs_template/research/z8-window-may_20261229/results.json](data/local/soxs_template/research/z8-window-may_20261229/results.json)
- [tools/soxs_template/test_z8_window.py](tools/soxs_template/test_z8_window.py)
- [tools/soxs_template/z8_window.py](tools/soxs_template/z8_window.py)
- [tools/soxs_template/z8_window_may.py](tools/soxs_template/z8_window_may.py)
- [workspace.md](workspace.md)
- [manifest.json](manifest.json)
