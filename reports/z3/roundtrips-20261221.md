# Z3 短线交易体系 · 完整交易研究

2026-12-21 · Z3-RT-3to5@0.1.0 · 探索阶段，未通过稳健性验收

**保留 Z3.73-20。** 用独立的 10 万 USDT 账本研究 ETH、SOL。新体系让平均持单从 28.04 天缩短至 6.33 天，盈亏比由 1.60 提高到 2.18，胜率由 59.26% 降至 44.58%。每笔等权净收益从 3.33% 降到 2.19%。原版可以两币并持和加减仓，独立短线单次只持一币，不能把两者的差额视作组合增量。

## 如何交易

- **开单**。纽约共同收盘时，原版允许持有且过去 5 个收盘间隔上涨、跑赢另一币。三项首次同时满足才挂一轮。空仓等待，不追单。
- **仓位**。入场权重取原版该币目标、10%、0.4% 除以最近 20 个共同收盘收益波动率中的最低值。原版目标只作为入场上限和归零保护。持仓期间不追加。
- **退出**。从首笔成交后的第一个共同收盘计时。第三次复核含预估退出费的盈亏，未盈利申请减半。第四次仍未盈利则全退，第五次及原目标归零时优先全退。限价未成交继续承担风险。83 笔中 68 笔超过 120 小时。
- **验收**。原版按币种从零到零核算，首尾不完整单单列。独立策略内部以同样开仓条件的固定 5 期方案为对照。主成本 10 基点、压力成本 30 基点，含资金费。10 个版本的局部八块 PBO 为 22.86%。推迟一个决策后两档 Calmar 均落后对照。未通过 126 窗口检验。完整试验族与独立前瞻仍不足，未晋升，未交易。

## 交付文件

|用途|材料|
|---|---|
|查看详细分析|[报告](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/report.md) · [离线 HTML 文件](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-roundtrips_20261221.html) · [校验绑定](../../research/z3-20261220/data/local/soxs_template/backtest_catalog/z3-roundtrips_20261221.binding.json)|
|查看每笔交易|[交易明细 CSV](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/trades.csv) · [逐笔成交与净值](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/ledger.json) · [原版完整交易](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/original.json)|
|检查口径与结果|[冻结协议](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/protocol.json) · [全部指标与门槛](../../research/z3-20261220/data/local/soxs_template/research/z3-roundtrips_20261221/results.json)|
|复核研究|[回放工具](../../research/z3-20261220/tools/soxs_template/z3_roundtrips.py) · [报告生成](../../research/z3-20261220/tools/soxs_template/z3_roundtrips_report.py) · [离线验证](../../research/z3-20261220/tools/soxs_template/z3_roundtrips_verify.py)|

下载 HTML 后可离线切换版本、成本和币种。CSV 时间为 UTC，weight 和 r 以小数表示，hours 为自然小时，basis、net、fees 和 funding 单位为 USDT。JSON 成交三元组依次是相对 origin 的分钟数、有符号交易步数和价格，步数乘 step 为数量。

在本提交的 research/z3-20261220 目录运行 `python -B tools/soxs_template/z3_roundtrips_verify.py` 即可用标准库验证。完整重放依赖本机经校验的分钟行情及资金费缓存、兼容的 Quant 研究环境和空的该轮输出目录。本次未发布行情缓存和私有账户记录。半导体原生短窗没有完整净头寸往返样本，未套用加密参数。
