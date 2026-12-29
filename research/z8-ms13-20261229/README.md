# MS13–16｜跨周期稳定性与收益来源

[中文报告](data/local/soxs_template/research/z8-ms13-16_20261229/report.md) · [交互月选切回，下载 HTML 后打开](data/local/soxs_template/backtest_catalog/z8-ms13-16_20261229/MSF.html) · [研究角色](data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/research.json) · [纸面观察协议](data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/plan.json)

MS02 固定为全窗研究母版，MS01 为 HYPE 入篮后的重点对照。MS03A/B 只作观察。2022 年 1 月一次月选足以翻转 MS02 相对 MS01 的全窗领先。保留反证和旧版过拟合记录，正式 R 和 JLR96 不变。MS16 仅封存纸面计划，同步输入未就绪，独立收益期为零。没有订单或自动任务。

## 核对

在此目录运行 `python -B verify.py` 可核对归档、96 组分窗年化与 Calmar、22 组干预及分解恒等式。完整回放使用原研究环境、原始行情和[上一轮冻结版](https://github.com/chengquansen-comments/Quant/blob/0d593a1d02b95bd9487876d0b2a20b6b84b037c4/research/z8-ms-20261229/README.md)。固定输入与工作区路径见各阶段协议。历史协议绑定封存时的脚本清单，复核时保留原文件，勿覆盖冻结结果。执行顺序如下。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_msf_design
python -B -m tools.soxs_template.z8_msf_switch
python -B -m tools.soxs_template.z8_msf_evidence
python -B -m tools.soxs_template.z8_msf_forward verify
python -B -m tools.soxs_template.z8_msf_report
```

前瞻协议以已封存文件为准，不重建旧时间戳。历史区间固定到 2026-12-10，首 109 期有代理限制。全部文件是只读研究交付。

## 文件

- [data/local/soxs_template/backtest_catalog/z8-ms13-16_20261229/MSF.binding.json](data/local/soxs_template/backtest_catalog/z8-ms13-16_20261229/MSF.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-ms13-16_20261229/MSF.html](data/local/soxs_template/backtest_catalog/z8-ms13-16_20261229/MSF.html)
- [data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/disagreements.csv](data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/disagreements.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/protocol.json](data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/protocol.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/research.json](data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/research.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/results.json](data/local/soxs_template/research/z8-ms13-16_20261229/01-contract/results.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E01.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E01.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E02.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E02.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E03.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E03.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E04.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E04.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E05.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E05.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E06.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E06.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E07.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E07.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E08.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E08.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E09.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E09.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E10.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E10.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E11.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-E11.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U01.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U01.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U02.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U02.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U03.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U03.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U04.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-U04.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-confirm.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-confirm.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-events.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-events.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-full.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-full.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-post.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-post.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-pre.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched-pre.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/main-matched.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/protocol.json](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/protocol.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/results.json](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/results.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/selection.json](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/selection.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E01.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E01.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E02.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E02.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E03.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E03.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E04.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E04.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E05.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E05.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E06.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E06.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E07.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E07.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E08.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E08.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E09.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E09.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E10.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E10.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E11.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-E11.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U01.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U01.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U02.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U02.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U03.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U03.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U04.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-U04.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-confirm.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-confirm.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-events.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-events.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-full.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-full.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-post.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-post.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-pre.npz](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched-pre.npz)
- [data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched.csv](data/local/soxs_template/research/z8-ms13-16_20261229/02-counterfactual/stress-matched.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/bootstrap.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/bootstrap.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/calendar.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/calendar.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/concentration.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/concentration.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/cycle.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/cycle.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/daily.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/daily.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/decomposition.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/decomposition.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/drift.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/drift.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/five.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/five.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/metrics.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/metrics.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/nonadditive.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/nonadditive.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/periods.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/periods.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/protocol.json](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/protocol.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/relative.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/relative.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/results.json](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/results.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/splitMatch.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/splitMatch.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/stress.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/stress.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/transfer.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/transfer.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/windows.csv](data/local/soxs_template/research/z8-ms13-16_20261229/03-evaluation/windows.csv)
- [data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/plan.json](data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/plan.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/protocol.json](data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/protocol.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/results.json](data/local/soxs_template/research/z8-ms13-16_20261229/04-observation/results.json)
- [data/local/soxs_template/research/z8-ms13-16_20261229/report.md](data/local/soxs_template/research/z8-ms13-16_20261229/report.md)
- [data/local/soxs_template/research/z8-ms13-16_20261229/state.json](data/local/soxs_template/research/z8-ms13-16_20261229/state.json)
- [tools/soxs_template/z8_msf_design.py](tools/soxs_template/z8_msf_design.py)
- [tools/soxs_template/z8_msf_evidence.py](tools/soxs_template/z8_msf_evidence.py)
- [tools/soxs_template/z8_msf_forward.py](tools/soxs_template/z8_msf_forward.py)
- [tools/soxs_template/z8_msf_report.py](tools/soxs_template/z8_msf_report.py)
- [tools/soxs_template/z8_msf_switch.py](tools/soxs_template/z8_msf_switch.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
