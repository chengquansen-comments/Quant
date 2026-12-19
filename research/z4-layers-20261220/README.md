# Z4-L · 为什么放开配置后收益下降

从正式 Z3.73-20@0.1.0 开始，保持底层策略、趋势、动态预算和保证金保护，逐步改动配置规则。原策略和登记均未修改。

**关键发现**　取消 35%～65% 边界并未稳定改善收益。每天重置减少了部分持续上涨期间的持仓。八腿倒波动还给长期空仓的 BTC 分量配置了较多资金，压低了 ETH 和 SOL 的实际仓位。等额到八腿倒波动的对数财富损失中，约 70% 来自加密内部配置。这个结论限于已见历史。

[完整回测报告](data/local/soxs_template/research/z4-layers-r1_20261220/report.md) · [交互归因表，下载后打开](layers.html) · [所有文件索引](INDEX.md) · [上轮 Z4](../z4-20261220/README.md)

|内容|入口|
|---|---|
|主试验|[冻结协议](data/local/soxs_template/research/z4-layers-r1_20261220/protocol.json) · [汇总](data/local/soxs_template/research/z4-layers-r1_20261220/results.json) · [全部路径](data/local/soxs_template/research/z4-layers-r1_20261220)|
|归因|[逐步、分年、分事件及顺序分解](data/local/soxs_template/research/z4-layers-r1_20261220/explain.json) · [等风险和等敞口](data/local/soxs_template/research/z4-layers-r1_20261220/pair_match.json)|
|目标及预算|[10 bp](data/local/soxs_template/research/z4-layers-r1_20261220/main-targets.json.gz) · [30 bp](data/local/soxs_template/research/z4-layers-r1_20261220/stress-targets.json.gz)|
|稳健性|[搜索族](data/local/soxs_template/research/z4-layers-r1_20261220/family.json) · [验收门槛](data/local/soxs_template/research/z4-layers-r1_20261220/gates.json) · [扩展训练与最佳段撤销](data/local/soxs_template/research/z4-layers-r1_20261220/replays.json.gz) · [全部对照](data/local/soxs_template/research/z4-layers-r1_20261220/comparisons.json.gz)|
|追加 BTC 机制诊断|[事后冻结协议](data/local/soxs_template/research/z4-mechanism_20261220/protocol.json) · [效应及 191 路累计复核](data/local/soxs_template/research/z4-mechanism_20261220/effects.json) · [追加账本](data/local/soxs_template/research/z4-mechanism_20261220/report.md)|
|复算|[研究代码](tools/soxs_template/z4_layers) · [校验器](verify.py) · [文件摘要](manifest.json) · [目录绑定](data/local/soxs_template/backtest_catalog) · [准备阶段失败记录](data/local/soxs_template/research/z4-layers_20261220/failed_run.json)|

## 复核方法

本目录执行 python -B verify.py 可用标准库检查 108 个双成本路径的净值、回撤、逐日分项、顺序分解、历史差额和清单。python -B dashboard.py 可重建交互表。运行 node test.js 可验证交互数据。完整回放还依赖本地分钟行情、上游历史输入及冻结模型，本包不包含原始行情库。

在具备完整研究环境的独立副本中，沿用上次 Z4 的 panel、allocation、study、review、bridge 模块，将仓库根目录和这两个研究脚本目录加入 PYTHONPATH。按 simulate、checks、explain、mechanism、effects、publish 顺序运行。共享原子写入、独立输出目录。首次准备阶段读取 infer_seeds 返回值数量有误，模拟前停止并单独保留。首轮 HRP、FAC 保留原趋势中心的情况及补充重算已在报告中标注。

log_parts 每行对应一个共同收盘区间，列为 BTC、ETH、SOL、HYPE、V7 净额、加密资金费、加密手续费。actual 为共同期末模拟加密持仓占权益。O0 到 H 的未入篮 HYPE 系数是母篮子公共缩放系数，目标始终为零，不代表分给 HYPE 的预算。只有 E 及之后的直配模型按实际成员解释预算。未观察到独立前瞻。所有策略维持研究用途。
