# Z4 · 统一资金池和重复风险

**维持 Z3.73-20@0.1.0 正式只读。** 双成本下全部七个中心均未通过验收。长窗以 Z3 的年化和最大回撤组合占优，原生短窗 HRP 表现较好。完全同源的副本可在配置之前合并。HYPE 的独立收益价值仍不确定。

[阅读完整报告](data/local/soxs_template/research/z4-pool_20261220/report.md) · [下载交互看板后本地打开](Z4.html) · [逐文件索引](INDEX.md) · [原始 Z3 入口](../z3-20261220/README.md)

|研究证据|入口|
|---|---|
|八腿重建，成交、资金费、头寸、目标、共享残差|[复核](data/local/soxs_template/research/z4-panel_20261220/report.md) · [主](data/local/soxs_template/research/z4-panel_20261220/main.json.gz) · [压](data/local/soxs_template/research/z4-panel_20261220/stress.json.gz) · [日历](data/local/soxs_template/research/z4-panel_20261220/clock.json.gz)|
|双成本 91 条路径、32 个配置试验、105 条历史路径|[冻结方案](data/local/soxs_template/research/z4-pool_20261220/protocol.json) · [实验目录](data/local/soxs_template/research/z4-pool_20261220) · [比较账本](data/local/soxs_template/research/z4-pool_20261220/comparisons.json.gz)|
|SOXS / SOXL、HYPE、资金挤占、复制、因素和风险贡献|[归因](data/local/soxs_template/research/z4-pool_20261220/attribution.json) · [主风险面板](data/local/soxs_template/research/z4-pool_20261220/main-risk-panel.json.gz) · [压风险面板](data/local/soxs_template/research/z4-pool_20261220/stress-risk-panel.json.gz)|
|PBO、DSR、时序检验、撤销、同金额重开|[搜索族](data/local/soxs_template/research/z4-pool_20261220/family.json) · [重放](data/local/soxs_template/research/z4-pool_20261220/replays.json.gz) · [逐项验收](data/local/soxs_template/research/z4-pool_20261220/gates.json)|
|追加大类分配隔离对照，仅归因|[方案](data/local/soxs_template/research/z4-bridge_20261220/protocol.json) · [结果与 138 路敏感性](data/local/soxs_template/research/z4-bridge_20261220/summary.json)|
|回测源程序、统计复算与绑定|[源码](tools/soxs_template/z4) · [独立校验](verify.py) · [清单](manifest.json) · [原子归档](data/local/soxs_template/backtest_catalog)|

## 如何核验

下载本目录后使用 Python 3.10 以上运行 `python -B verify.py`。只需标准库，可核验文件哈希、三组回测协议与绑定、双成本各 91 条路径的年化与回撤、A0 八腿对账、同源复制及 6/8 块 PBO。用 `node dashboard-test.js Z4.html` 检查 64 种切换。看板无网络请求。

重做分钟模拟需完整 Quant 研究环境和本地历史行情。此包包含分析账本与程序，未分发原始分钟库、历史模型的全部依赖或账户信息。以上游源码为基础，补入此目录中的 tools 文件，在具备原冻结输入的研究副本中按 panel、study、review、bridge、attribution、report 顺序运行对应 Python 脚本，项目根目录和脚本目录加入 PYTHONPATH。使用 Python 3.11、NumPy 1.26.4。请使用独立输出目录复核，保留原证据。dashboard.py 的参数是本交付目录。复核期间一次保证金阶梯数组维度错误在生成归因文件前修复，未修改模拟路径或实验协议。

## 读数约定

- clock 的时间为 UTC 毫秒。持仓和下期目标共 1,301 行，净收益 1,300 行。第 i 行收益为 i 至 i+1。现金、实际成交数量、价格、分币种交易费和资金费在 panel 中按自然日登记。原始 V7 订单单位随通道不同，不能直接加总。
- 面板 unit 前四列为冻结币种目标单独执行，后四列为 V7 扣除资金迁移并分摊共享项后的分量。独立交易条件、资金费和 V7 融资本身具有模型假设。contributions 为 A0 实际模拟成交和 V7 日代理按共同期初账户归一的损益，可精确加总。risk-panel 的持仓后 3 列为代理目标，按分档估算维持保证金，不是账户实值。未使用后收盘小时线决定交易点。
- 每条路径的 metrics 和 path 是长窗。native 为独立七合约短窗，delay 为多延迟一轮，half 为减仓限半。费用和换手的 execution 项仅涵盖对应成交引擎，V7 长窗底层历史费用已内含，额外调整换手见 attribution。A0 的 V7 代理沿用原账本，无额外重估。
- 同源复制通过先合并再核验计划相等复用净值，近似复制另算。A7 和 Tdown 是相同结构的复核。事件按原 13 区间记账，跨事件经济独立性不能保证。HYPE 基于当时的篮子切换，退场由删除与三币延续诊断，未假设观察过真实退市。未开启任何交易、自动晋升、会话交接或前瞻调度。
