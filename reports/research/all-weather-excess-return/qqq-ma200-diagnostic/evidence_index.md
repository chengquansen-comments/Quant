# A4 × QQQ MA200 单规则诊断

冻结策略版本 `AW-A4-QQQ-MA200-HALF@1.0.0`。等敞口固定对照按 QQQ 日均实际仓位配平。所有区间为已见历史。

继承 [X2 证据与离线复现包](https://github.com/chengquansen-comments/Quant/blob/441161e9c7c8375a2c3b620117e539532224a9cb/reports/research/all-weather-excess-return/x2-feasibility/evidence_index.md)。

解压 X2 的离线复现包，将本提交同名工具复制到其 tools/market，再运行以下命令。

```sh
python -m tools.market.all_weather_qqq_ma200
```

- [protocol.json](protocol.json)
- [result.json](result.json)
- [comparison.csv](comparison.csv)
- [bootstrap.csv](bootstrap.csv)
- [daily_ledger_10bp.csv.gz](daily_ledger_10bp.csv.gz)
- [signals.csv](signals.csv)
- [protection_events.csv](protection_events.csv)
- [baseline_and_accounting_check.json](baseline_and_accounting_check.json)
- [manifest.sha256.json](manifest.sha256.json)
- [诊断源码](../../../../tools/market/all_weather_qqq_ma200.py)
