# Z4-N · 活跃策略腿能否使用空仓额度

**保留 Z3.73-20@0.1.0 正式只读。** 在八腿中单独估计持仓风险能纠正部分错配。原比例跨类释放的 N4 有较高年化，但等名义和等波动后均落后。直接放开的 N8 集中接收半导体风险，回撤扩大至 36.05% / 36.64%。

[完整回测与版本账本](data/local/soxs_template/research/z4-active_20261220/report.md) · [独立交互看板，下载打开](active.html) · [逐文件索引](INDEX.md) · [上一轮 Z4-L](../z4-layers-20261220/README.md)

|核验内容|材料|
|---|---|
|因果时钟、活跃期、资格、阈值及邻域|[协议](data/local/soxs_template/research/z4-active_20261220/protocol.json) · [主成本状态](data/local/soxs_template/research/z4-active_20261220/main-state.json.gz) · [压力成本状态](data/local/soxs_template/research/z4-active_20261220/stress-state.json.gz)|
|各腿预算、流向、真实模拟成交与持仓|[所有路径与目标](data/local/soxs_template/research/z4-active_20261220) · [转移矩阵与贡献](data/local/soxs_template/research/z4-active_20261220/attribution.json) · [主压汇总](data/local/soxs_template/research/z4-active_20261220/results.json)|
|双成本匹配、时序与撤销|[比较账本](data/local/soxs_template/research/z4-active_20261220/comparisons.json.gz) · [扩展训练和最佳段重放](data/local/soxs_template/research/z4-active_20261220/replays.json.gz)|
|抗过拟合|[完整检验项](data/local/soxs_template/research/z4-active_20261220/gates.json) · [可追溯试验族](data/local/soxs_template/research/z4-active_20261220/family.json) · [累计收益矩阵](data/local/soxs_template/research/z4-active_20261220/matrix-cumulative.json.gz)|
|复现|[研究代码](tools/soxs_template/z4_active) · [独立校验](verify.py) · [文件清单](manifest.json) · [目录绑定](data/local/soxs_template/backtest_catalog/z4-active_20261220/backtest_record.json)|

## 复核方法

下载本目录后用 Python 3.10+ 执行 python -B verify.py，复核清单、回测目录绑定、两档各 25 条路径、逐期损益、预算守恒、借出时模拟持仓、下一轮生效和八块 PBO。python -B dashboard.py 可重建看板，node test.js 检查 18 个视图。所有文件均可离线查阅。

若要从原始行情重新成交，需本地 Quant 历史环境与冻结源数据，沿用 [Z4 工具](../z4-20261220/tools/soxs_template/z4) 和 [Z4-L 工具](../z4-layers-20261220/tools/soxs_template/z4_layers)。在独立研究副本中将项目根目录以及三个工具目录加入 PYTHONPATH，使用 Python 3.11、NumPy 1.26.4，按 research.py、examine.py、writeup.py 顺序运行。原始分钟库、全部历史模型依赖和账户信息未包含在交付物中。

## 数据字典

- O0 对应基准 Z4-N0。编号以 80 和 120 结尾的路径为邻域。plan 文件含逐日分配，cap 为借出前预算，flow 的行是借出腿、列为接收腿，coef 是改动后分量系数，credit 为 V7 日代理。state 文件的 panel 按决策序号记录持仓风险、活跃率和全期风险。未入篮的 HYPE 不得参与。
- 无 plan 后缀的路径含 1,300 期共同收盘收益和 1,891 个自然日收益。actual 为每期期末加密模拟名义占权益，log_parts 依次为四币毛损益、V7 净额、资金费和手续费的对数贡献。原生七合约短窗、额外延迟和限半压力另列，沿用主路径的低频分配授权。
- 双月调拨只改变组合分配。策略持仓与信号由冻结底层提供，资金释放按预算份额计量，不能当成可提现余额。V7 基于有符号分量和共享代理残差。完整搜索历史和独立前瞻均不充分。无交易、无策略晋升、无外部会话联络。
