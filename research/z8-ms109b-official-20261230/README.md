# MS109b 独立正式只读登记

北京时间 2026 年 12 月 30 日，用户直接指定 `Z8.MS109b@0.1.0`。本次只建立独立的只读检阅身份，原有 J01 默认、R、JLR96 研究基准及 JYP06 与 Z3 并列检阅安排均不变。无生产实例、自动运行、委托或撤单权限。目录内无私人账户数据、首期衔接包或交易记录。

- [版本登记](data/local/soxs_template/research_champions/MS109b-v0.1.0.json) 与 [独立指针](data/local/soxs_template/research_champions/active_ms109b.json)
- [两成本十四条路径核对](data/local/soxs_template/research_champions/ms109b-v0.1.0/parity.json)
- [正式检阅手册](runbooks/ms109b-official-review.md)、[实现约定](scope.md)、[登记入口](tools/soxs_template/z8_ms109b_official.py) 及 [独立审批](tools/soxs_template/z8_ms109b_review.py)
- [MS103 至 MS114 的版本与压力证据](https://github.com/chengquansen-comments/Quant/blob/6b2fc894e82f3b4f49ac5c154c9e05418a5d643c/research/z8-ms103-20261230/data/local/soxs_template/research/z8-ms103-114_20261230/review.md)
- [MS115 至 MS118 的后续比较](https://github.com/chengquansen-comments/Quant/blob/aeac0eaa7b4b3f377ccecf5f4f81f07ae1d2856d/research/z8-ms115-20261230/data/local/soxs_template/research/z8-ms115-118_20261230/report.md)

固定 75,000 U 历史模拟的全窗年化为 383.22%／343.83%，日历回撤 22.933%／23.962%，较低 Calmar 为 14.3488。正常成交下的分钟持仓压力曾达到 100.57%／100.37%。统计上未通过稳健性和压力验收。历史模拟不能替代当期账户的独立结转记录。

下载此目录后，保留原始文件字节和相对路径，运行 `python -B verify.py` 可离线核实登记、权限、代码摘要及复核路径。完整检阅需要已有 Quant 工作区与本地冻结行情、历史研究依赖、实际只读查询及已核实的本版衔接。依赖包与数据不随此登记全部复制。私有文件只留在本机。上游齐备但缺本版衔接时，`verify` 会报告 `independent_inputs_missing`，不会填造目标。

## 文件索引

- [data/local/soxs_template/research_champions/MS109b-v0.1.0.json](data/local/soxs_template/research_champions/MS109b-v0.1.0.json)
- [data/local/soxs_template/research_champions/active_ms109b.json](data/local/soxs_template/research_champions/active_ms109b.json)
- [data/local/soxs_template/research_champions/ms109b-v0.1.0/parity.json](data/local/soxs_template/research_champions/ms109b-v0.1.0/parity.json)
- [runbooks/ms109b-official-review.md](runbooks/ms109b-official-review.md)
- [scope.md](scope.md)
- [tools/soxs_template/test_z8_ms109b_official.py](tools/soxs_template/test_z8_ms109b_official.py)
- [tools/soxs_template/z8_ms109b_age.py](tools/soxs_template/z8_ms109b_age.py)
- [tools/soxs_template/z8_ms109b_direction.py](tools/soxs_template/z8_ms109b_direction.py)
- [tools/soxs_template/z8_ms109b_inventory.py](tools/soxs_template/z8_ms109b_inventory.py)
- [tools/soxs_template/z8_ms109b_official.py](tools/soxs_template/z8_ms109b_official.py)
- [tools/soxs_template/z8_ms109b_proof.py](tools/soxs_template/z8_ms109b_proof.py)
- [tools/soxs_template/z8_ms109b_review.py](tools/soxs_template/z8_ms109b_review.py)
- [tools/soxs_template/z8_ms109b_signals.py](tools/soxs_template/z8_ms109b_signals.py)
- [tools/soxs_template/z8_ms109b_snapshot.py](tools/soxs_template/z8_ms109b_snapshot.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
