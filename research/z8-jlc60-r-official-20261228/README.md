# R 晋升正式只读策略

2026-12-28 按用户指定登记 **Z8.JLC60-R@0.1.0**。19 组、29 项。独立检阅，JLR96 三仓研究基准、J01 默认检阅及 JYP06 与 Z3 并列检阅均保留。无自动下单、无实盘实例、无私有账户资料。晋升时等待纽约 2026-12-28 首次共同收盘及本版独立衔接凭证。

## 登记与检阅

[正式指针](data/local/soxs_template/research_champions/active_jlc60_r.json) · [完整登记与稳健性反证](data/local/soxs_template/research_champions/JLC60-R-v0.1.0.json) · [检阅手册](runbooks/jlc60-r-official-review.md) · [工作区新增规则](workspace.md)

## 晋升复核

| 75,000 U 固定执行规模 | 指数年化 | 最大回撤 | 共同收盘 Calmar | 超过 20% 回撤次数 / 天数 |
|---|---:|---:|---:|---:|
| 主成本 | 366.66% | 21.90% | 16.74 | 4 / 9 |
| 压力成本 | 326.44% | 23.59% | 13.84 | 4 / 19 |

2021-10-06 至 2026-12-10，已见历史 1,300 期。两档成本逐一复算常规、延迟一期、换仓阻塞、加密减仓半量、第三仓半量、去布油、94 期原生窗口共 14 条路径，并逐期核对两档成本的 2,600 帧组合审批与分仓账本。全为历史模拟。未通过量化验收。去重试验族 638 条路径八分块 PBO 为 62.86%，执行延迟、126/252 期和贡献集中度未达标，无独立前瞻。去布油后相对 JLR96 的终值增量转负，原生窗口落后，极端成交场景仍有模拟压力超过 100% 的日期。

[原始 JLV 研究](https://github.com/chengquansen-comments/Quant/blob/6825b903b0d9f935d7205af86827d3f0691a30dd/research/z8-jlv-20261228/README.md) · [JLA 反证与分解](https://github.com/chengquansen-comments/Quant/blob/715499a792e9e452c5c10fbc1606655b114e0d04/research/z8-jla-20261228/README.md)

## 归档索引

在本目录使用 Python 3 运行 `python -B verify.py` 可离线校验文件、登记、历史现金与复利指数。全路径重放依赖 Quant 工作区内冻结研究环境和原归档，详见手册。工作区验证通过 13 项专用测试、`go list ./...` 与 `go test -p 2 ./...`。

- [JLC60-R-v0.1.0.json](data/local/soxs_template/research_champions/JLC60-R-v0.1.0.json)
- [active_jlc60_r.json](data/local/soxs_template/research_champions/active_jlc60_r.json)
- [history.json](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/history.json)
- [main-crypto.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/main-crypto.csv)
- [main-inputs.json](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/main-inputs.json)
- [main-proof.json](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/main-proof.json)
- [main-third.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/main-third.csv)
- [main-v7.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/main-v7.csv)
- [stress-crypto.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/stress-crypto.csv)
- [stress-inputs.json](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/stress-inputs.json)
- [stress-proof.json](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/stress-proof.json)
- [stress-third.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/stress-third.csv)
- [stress-v7.csv](data/local/soxs_template/research_champions/jlc60-r-v0.1.0/stress-v7.csv)
- [jlc60-r-official-review.md](runbooks/jlc60-r-official-review.md)
- [test_z8_jlc60r_official.py](tools/soxs_template/test_z8_jlc60r_official.py)
- [z8_jlc60r_history.py](tools/soxs_template/z8_jlc60r_history.py)
- [z8_jlc60r_official.py](tools/soxs_template/z8_jlc60r_official.py)
- [z8_jlc60r_replay.py](tools/soxs_template/z8_jlc60r_replay.py)
- [z8_jlc60r_review.py](tools/soxs_template/z8_jlc60r_review.py)
- [verify.py](verify.py)
- [workspace.md](workspace.md)
- [文件校验清单](manifest.json)
