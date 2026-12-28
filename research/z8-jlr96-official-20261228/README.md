# JLR96 正式只读登记与三仓研究基准

用户于 2026-12-28 指定 `Z8.JLR96@0.1.0` 晋升。加密仓、半导体仓、第三仓均已确认后续以该版本内对应子仓为基准。JYP06 和 Z3 的并列检阅、J01 默认组合检阅不变。此次仅登记只读策略及研究基准，没有启动交易或改动生产运行状态。

[正式登记](data/local/soxs_template/research_champions/JLR96-v0.1.0.json) · [正式指针](data/local/soxs_template/research_champions/active_jlr96.json) · [三仓索引](data/local/soxs_template/research_champions/active_three_sleeve_baseline.json) · [检阅指南和数据字典](runbooks/jlr96-official-review.md) · [工作区约束增量](workspace.md)

## 同一组合的三个切片

历史从 2021-10-06 至 2026-12-10。原执行规模 75000 U，每个共同收益期固定规模执行并复合收益指数。HYPE 入篮前 982 期、入篮后 318 期。以下均值和损益来自同一套模拟账户，左主右压。名义占比不等于资金配额，也不代表当前实仓。

| 子仓 | 规则 | 平均名义占比 | 累计净贡献 U | 逐日基准 |
|---|---|---:|---:|---|
|加密|two、345，关闭 WXC15|33.53%／32.89%|295,315／273,664|[主成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-crypto.csv) · [压力成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-crypto.csv)|
|半导体|guarded，95% 压力线与跨日净义务|30.52%／31.15%|328,441／320,266|[主成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-v7.csv) · [压力成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-v7.csv)|
|第三仓|195 四标的，boost 保留预留|15.32%／15.44%|40,659／35,071|[主成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-third.csv) · [压力成本](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-third.csv)|

按决策日、结算日和成本关联。三张表的 net_usdt 之和等于组合本期净额，组合收益指数和第三仓预留均只读一次。后续必须将分仓改动放回完整组合重演。以两档共同收盘 Calmar 中较低者排序，保持原有等敞口及抗过拟合门槛。

## 证据与边界

主压 Calmar 为 16.5637／13.5718，指数年化 362.72%／322.13%，自然日最大回撤 21.90%／23.74%。两档超过 20% 回撤各 4 次。原研究等敞口、跨窗口、集中度和历史 PBO 有反证，减仓半量或延迟时出现过压力越线，尚无独立前瞻验收。用户指定不等于量化通过。

已逐字段复算主压各七种历史路径，另用只读计算器核对正常路径共 2600 个决策期的目标、审批、仓龄和 V7 下一期义务。首个独立检阅日是纽约 2026-12-28。没有本版前置组件、实际账户和相邻衔接输入时禁止使用历史模拟数据代填。发布包只含历史模拟材料，未包含真实账户。

保留目录结构运行 `python -B verify.py` 可用 Python 标准库离线验证三仓加总、复合净值、V7 净义务及文件绑定。完整重演和正式只读检阅使用 Quant 工作区原研究环境，需本机冻结上游材料。此包新增代码路径相对工作区根目录。原历史证据目录为同一分支的 research/z8-jlr-20261228。

## 全部文件

- [data/local/soxs_template/research_champions/JLR96-v0.1.0.json](data/local/soxs_template/research_champions/JLR96-v0.1.0.json)
- [data/local/soxs_template/research_champions/active_jlr96.json](data/local/soxs_template/research_champions/active_jlr96.json)
- [data/local/soxs_template/research_champions/active_three_sleeve_baseline.json](data/local/soxs_template/research_champions/active_three_sleeve_baseline.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/history.json](data/local/soxs_template/research_champions/jlr96-v0.1.0/history.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/main-crypto.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-crypto.csv)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/main-inputs.json](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-inputs.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/main-proof.json](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-proof.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/main-third.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-third.csv)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/main-v7.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/main-v7.csv)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-crypto.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-crypto.csv)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-inputs.json](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-inputs.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-proof.json](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-proof.json)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-third.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-third.csv)
- [data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-v7.csv](data/local/soxs_template/research_champions/jlr96-v0.1.0/stress-v7.csv)
- [manifest.json](manifest.json)
- [runbooks/jlr96-official-review.md](runbooks/jlr96-official-review.md)
- [tools/soxs_template/test_z8_jlr96_official.py](tools/soxs_template/test_z8_jlr96_official.py)
- [tools/soxs_template/z8_jlr96_history.py](tools/soxs_template/z8_jlr96_history.py)
- [tools/soxs_template/z8_jlr96_official.py](tools/soxs_template/z8_jlr96_official.py)
- [tools/soxs_template/z8_jlr96_replay.py](tools/soxs_template/z8_jlr96_replay.py)
- [tools/soxs_template/z8_jlr96_review.py](tools/soxs_template/z8_jlr96_review.py)
- [verify.py](verify.py)
- [workspace.md](workspace.md)
