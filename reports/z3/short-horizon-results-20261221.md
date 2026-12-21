# Z3 短线改造 · 第一阶段研究结果

2026-12-21　|　基线 Z3.73-20@0.1.0　|　[原始规划](short-horizon-plan-20261221.md)

**保留原版。** 在 ETH、SOL 新开目标上，分批进入降低了首轮两档成本下的年化收益。走弱减仓对回撤有小幅帮助，收益改善缺乏跨期和跨事件支持。四个中心方案全部未通过。未调整正式版和影子版，未发出委托。

## 哪些交易值得关注

98 个新开目标中，按主成本只有 67 个属于可独立归因的模拟首单，26 个首单未成交，5 个已有旧仓。主成本首收亏损 39 个，至第五个收盘平均从 −2.669% 修复到 −0.075%，其中 18 个转正。等权首单收益不能直接推导组合收益。V7 普通加档 38 段只能读取整仓背景，未验证新增 0.25 倍的单独贡献。

## 同一历史账本的比较

历史混合长窗为 2021-10-06 至 2026-12-10。年化、最大回撤和 Calmar 按共同收盘，主成本 10 基点、压力成本 30 基点。收益为复利模拟值。

|方案|主成本年化|主成本回撤|主成本 Calmar|压力年化|压力回撤|压力 Calmar|
|---|---:|---:|---:|---:|---:|---:|
|原版|209.42%|26.13%|8.0137|186.59%|27.99%|6.6656|
|入场暂缓 10%|207.84%|25.94%|8.0125|185.97%|27.98%|6.6458|
|双弱减仓，最多 5%|209.31%|26.11%|8.0171|186.50%|27.75%|6.7198|
|限期入场|208.54%|26.00%|8.0210|186.53%|28.32%|6.5875|
|限期减仓|209.38%|26.11%|8.0194|186.55%|28.00%|6.6634|

- 首轮按新开后连续正目标的截至当日最低权重计算调整量。减仓中心在锚后第三次收盘同时下跌且落后于另一币时撤 2.5%，第五次持续双弱且创新低再撤 2.5%。确认修复后恢复。按信号目标时钟，无须假定已成交。
- 2025-02-10 至 2025-03-04 一组事件占首轮减仓主成本正贡献的 60.73%。撤销后主成本 Calmar 为 8.0131，低于原版。该方案虽减轻回撤，两档成本的期末财富都低于原版。
- 看到首轮结果后，另行冻结限期对照。锚后第 4 次收盘最多留一档差额，第 5 次恢复当时原目标，并取消第 5 次追加减仓。主成本下减仓影响由 207 个日期降到 34 个。该对照同时改变了恢复和第二档减仓，不能单独归因于到期。
- 七合约原生短窗仅 95 个收盘，四个中心的 Calmar 均高于原版。与混合长窗分列，样本短，未作为前瞻。12 组累计八块 PBO 为 54.29%，六块为 70%。未覆盖母版更早尝试，指标只作诊断。全窗等目标对照不能替代真实成交敞口匹配。未完成严格滚动外推和独立前瞻。
- 后续优先分解未成交、迟到成交和残留库存的机会损失，再决定是否研究报价。择标与 V7 增量的独立改造仍待单独验证。

## 研究档案

### 首单归因

[报告](../../research/z3-20261220/data/local/soxs_template/research/z3-st-audit_20261221/report.md) · [协议](../../research/z3-20261220/data/local/soxs_template/research/z3-st-audit_20261221/protocol.json) · [结果](../../research/z3-20261220/data/local/soxs_template/research/z3-st-audit_20261221/results.json) · [账本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-audit_20261221/ledger.json) · [HTML 源文件](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-audit_20261221.html) · [绑定记录](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-audit_20261221.binding.json)

### 分批入场与走弱减仓

[报告](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/report.md) · [协议](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/protocol.json) · [结果](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/results.json) · [账本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/ledger.json) · [主成本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/main.json) · [压力成本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-pacing_20261221/stress.json) · [HTML 源文件](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-pacing_20261221.html) · [绑定记录](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-pacing_20261221.binding.json)

### 限期对照

[报告](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/report.md) · [协议](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/protocol.json) · [结果](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/results.json) · [账本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/ledger.json) · [主成本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/main.json) · [压力成本](../../research/z3-20261220/data/local/soxs_template/research/z3-st-bounded_20261221/stress.json) · [HTML 源文件](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-bounded_20261221.html) · [绑定记录](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-st-bounded_20261221.binding.json)

## 复核

代码按运行顺序为 [z3_st_audit.py](../../research/z3-20261220/tools/soxs_template/z3_st_audit.py)、[z3_st_pacing.py](../../research/z3-20261220/tools/soxs_template/z3_st_pacing.py)、[z3_st_bounded.py](../../research/z3-20261220/tools/soxs_template/z3_st_bounded.py)、[z3_st_report.py](../../research/z3-20261220/tools/soxs_template/z3_st_report.py)、[z3_st_verify.py](../../research/z3-20261220/tools/soxs_template/z3_st_verify.py)。

在归档目录 `research/z3-20261220` 执行 `python -B tools/soxs_template/z3_st_verify.py`，只用 Python 标准库复核发布文件、账本和收益指标。完整重放需在兼容 Quant 研究环境使用原始分钟行情、资金费率及清单，按协议哈希核验，使用空的相应运行目录。该提交未重新分发本机行情缓存和私有对账数据。报告生成使用 Python Markdown。
