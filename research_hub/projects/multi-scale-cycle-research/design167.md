# R167–168 · SKEW-PRICE 1.0 · 不对称价格与总风险

参考 [Cboe SKEW 白皮书](https://cdn.cboe.com/resources/indices/documents/SKEWwhitepaperjan2011.pdf) 及 [2025 咨询结果](https://cdn.cboe.com/resources/release_notes/2025/Consultation-Results-Regarding-Proposed-Changes-to-the-Cboe-SKEW-Index-SKEW-.pdf)。SKEW 是基于期权的非对称风险价格，不能当作未来物理概率。保守止于 2025-06-30，避免跨后续定义争议。沿用 R21 当次下载的 Cboe 原档，仅取同一 SPY 交易日、无填充。收盘筛选按完整会话退两天，若盘前观测另退一会话，以确保盘前瞬间只使用已完成历史。记录缺口和关联。

R168 检验加入 SKEW 水平后在已有 log VIX 和自身价格状态之外能否降低真实 SOXS 五日路径事件误差。一个目标两个时钟。前收盘时 S=Down+log VIX，C=B+log VIX。次日盘前按同一批信息再加已经发生的 g，S、C 同加 g。对照 U、前收 Down、B、两组各加 log VXN 版本。S 与 C 分别再加 SKEW，逻辑回归同 screen.fit。按信息时钟所在季度训练，严格季前成熟至少 500 日、发现期 end < 2023。各自须改善 ≥1%，胜同时点 VXN 项，C 扩展胜所有不含 SKEW 的对手。至少 3 年、过半年正、删年和去最强两个 28 原点块后正、分离 100 原点且 30 阳性，才锁定后段历史反证。若后段不足不得晋级。资料源的当时实收未知，不复用旧 VIX 单因子做新候选。
