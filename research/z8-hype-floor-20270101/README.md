# Z8 有 HYPE 段独立门槛

用户要求有 HYPE 段不能落后。按 z8-hype-floor@1.0.0 复核 MS188D、MS189R 和 MS190–193 的九个方案，均与唯一正式版 MS185EM 比较。2025-09-05 至 2026-12-10 的 318 个共同收益期中，没有方案通过。仅用于淘汰，不据此反向改参。历史研究和实盘检阅均保持不变。

- [分成本复核表](data/local/soxs_template/research/z8-hype-floor-r1_20270101/report.md) · [44 组记录](data/local/soxs_template/research/z8-hype-floor-r1_20270101/cells.csv)
- [新增规则](rule.md) · [核验函数](tools/soxs_template/z8_hype_floor.py) · [原研究资料](https://github.com/chengquansen-comments/Quant/tree/15c0afd2537e37553fe439baa66651b42915dbfe/research/z8-ms190-20270101)

本目录运行 `python -B verify.py` 可核对清单、比较结论及边界。原 Quant 工作区运行 `python -B -m tools.soxs_template.z8_hype_floor_review_r1` 核对冻结净值。初版写入结果后尝试重复登记，保护机制拒绝覆盖。r1 直接核对系统生成的登记，两次结果表与报告逐字节相同。规则文件仅摘录此次新增部分。

## 索引

- [data/local/soxs_template/backtest_catalog/z8-hype-floor-r1_20270101/backtest.html](data/local/soxs_template/backtest_catalog/z8-hype-floor-r1_20270101/backtest.html)
- [data/local/soxs_template/backtest_catalog/z8-hype-floor-r1_20270101/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-hype-floor-r1_20270101/backtest_record.json)
- [data/local/soxs_template/research/z8-hype-floor-r1_20270101/cells.csv](data/local/soxs_template/research/z8-hype-floor-r1_20270101/cells.csv)
- [data/local/soxs_template/research/z8-hype-floor-r1_20270101/protocol.json](data/local/soxs_template/research/z8-hype-floor-r1_20270101/protocol.json)
- [data/local/soxs_template/research/z8-hype-floor-r1_20270101/report.md](data/local/soxs_template/research/z8-hype-floor-r1_20270101/report.md)
- [data/local/soxs_template/research/z8-hype-floor-r1_20270101/results.json](data/local/soxs_template/research/z8-hype-floor-r1_20270101/results.json)
- [data/local/soxs_template/research/z8-hype-floor-r1_20270101/summary.csv](data/local/soxs_template/research/z8-hype-floor-r1_20270101/summary.csv)
- [rule.md](rule.md)
- [tools/soxs_template/z8_hype_floor.py](tools/soxs_template/z8_hype_floor.py)
- [tools/soxs_template/z8_hype_floor_review.py](tools/soxs_template/z8_hype_floor_review.py)
- [tools/soxs_template/z8_hype_floor_review_r1.py](tools/soxs_template/z8_hype_floor_review_r1.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
