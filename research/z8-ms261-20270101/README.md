# MS261–265 · 五行优化空间估计

**首选研究木生火的衔接，重点是修复后的第二步是否该继续增持。正式 MS185EM 的原倍率主窗，允许每 63 期事后选一次且最大回撤不增加时，木的年化改善上限为 5.40／4.51 点，等风险为 4.57／4.50 点。研究版 MS254C 则以火为首。排序随底座变化。**

下一轮先检验第一步小额尝试后，市场能否持续修复，再决定是否释放第二步额度。同步检验失败时暂停追加、原有仓位不动及延后再入的代价。保留火为独立对照，土和金作生存约束，水只检验有退出阻塞时的边际价值。现有五个动作均未证明有能力稳定取得双档年化增加 20 点或回撤减 5 点的实质改善。

### 看结果

- [完整中文报告](data/local/soxs_template/research/z8-ms261-265-elements_20270101/report.md) · [交互图，下载后在浏览器打开](MS265-view.html) · [研究状态](data/local/soxs_template/research/z8-ms261-265-elements_20270101/state.json)
- [每 63 期的独立目标上限](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/frontier.csv) · [分块长度敏感性](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/hindsight.csv) · [同一动作在两种成本的共同空间](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/common.csv) · [上期选择是否延续](data/local/soxs_template/research/z8-ms261-265-elements_20270101/04-checks/persistence.csv)
- [完整交易回放与代价](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/constant.csv) · [净值、年化和回撤](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/basic.csv) · [木火的周期归因](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/cycle.csv) · [土金重叠](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/overlap.csv)
- [修复到扩张的逐次记录](data/local/soxs_template/research/z8-ms261-265-elements_20270101/05-transition/history.csv) · [转折分组](data/local/soxs_template/research/z8-ms261-265-elements_20270101/05-transition/summary.csv) · [固定区间收益来源](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/blocks.csv)
- [校准记录](data/local/soxs_template/research/z8-ms261-265-elements_20270101/02-risk/summary.csv) · [事件剔除及窗口胜率](data/local/soxs_template/research/z8-ms261-265-elements_20270101/03-ceiling/stability.csv) · [有 HYPE 四格核对](data/local/soxs_template/research/z8-ms261-265-elements_20270101/04-checks/floor.csv)

### 解释范围

2021-05-03 至 2026-12-10 的共同日账本，去掉前 109 期代理的主窗从 2021-10-06 收盘起，共计 1,300 期，按 75,000 U 固定执行规模逐期复合净收益。主／压成本并列。每一项为独立权限试验，使用基准、轻档、边界档的真实模拟成交路径。原倍率和等风险分别计算。只做常规情景的上限诊断，不等于完整晋升验收。

按 63 个共同收益期事后选档，跨段保留净值和高水位，但允许直接借用各条账本起始的库存和资金状态，额外交接成本不计。每列各自最优，不能相加，也不能外推为五行所有可能策略的全局上限。双成本对应列分别求界，另给出同档敏感性。目标名义、实仓、未平和压力按原三仓规则处理。未变更策略、实盘检阅或委托。

### 复核与代码

- [冻结试验](data/local/soxs_template/research/z8-ms261-265-elements_20270101/00-plan/protocol.json) · [信号支持度](data/local/soxs_template/research/z8-ms261-265-elements_20270101/00-input/support.csv) · [复现核验](data/local/soxs_template/research/z8-ms261-265-elements_20270101/00b-check/proof.csv) · [首次中断记录](data/local/soxs_template/research/z8-ms261-265-elements_20270101/01-probes/failed_run.json)
- [五行职责原标准](data/local/soxs_template/research/z8-wx41-review_20261227/standard.md) · [动作](tools/soxs_template/z8_mun_model.py) · [修订账本](tools/soxs_template/z8_mun_book_r1.py) · [上限算法](tools/soxs_template/z8_mun_math.py) · [指标](tools/soxs_template/z8_mun_analysis.py)
- [复核脚本](verify.py) · [哈希清单](manifest.json) · [全部文件](files.md) · [上一轮基准研究](https://github.com/chengquansen-comments/Quant/blob/feb52cc7bb3406d7216276cad7ada1c93c07b975/research/z8-ms257-20270101/README.md)

完整下载本目录后，使用 Python 3.10 以上与 NumPy 1.26 执行 `python -B verify.py`。脚本校验清单、四个基准复现结果、88 条路径、净值指标、等风险误差与动态规划边界。小样本用穷举核对。首轮跨任务报价回调中断，保留中断证据。修订版重建所有路径，非水动作不改报价。

独立从行情重放还需 Quant 原工作区同版历史输入、冻结上游和分钟行情。原始行情及账户资料未分发。项目指定 Python 环境下，保持数值线程为一、低优先级、各会话共享最多六进程，已封存阶段校验后跳过。完整重跑顺序如下。

```powershell
python -B -m tools.soxs_template.z8_mun_base
python -B -m tools.soxs_template.z8_mun_batch book_r1 runs_r1
python -B -m tools.soxs_template.z8_mun_finish analysis audit transition report
```
