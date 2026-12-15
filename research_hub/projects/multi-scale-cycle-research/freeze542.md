# US-CURVATURE 1.1 · R542 · 历史 L2 冻结

仅核查 R536、R537 五项探索候选。风险对数为 ETH、ETH_BTC，波动升高为 BTC、ALT、ETH_BTC。设计和日历完全按 design534.md、weekly541.py。不可读主程序的已有评分或派生价格作为独立重建输入。使用原始 H:/Quant/data/local/data_center 的 snapshot.json 指定 observations parquet，及 R05 basket.json 的 panel_sha 绑定 .local/basket.csv。原生两腿 ETH、SOL 到 2025-09-04，次日含 HYPE，复核每日几何链接。BTC 用 btc、ETH 用 eth、ALT 用 basket、ETH_BTC 用 eth 除 btc。日收 20:00 UTC，所有价格用自然对数，基准日 2021-09-01…2026-12-04。

收益率对应 source=fred、series=DGS2/DGS10/DGS30、quality PASS 的 observation_time UTC 日期和最早 vintage_start，若同版冲突停止。周一 2016-10-10 至 2026-10-19，选三期限都有值、最晚首版日期+2 自然日 ≤ 该周一前的周六、观察日在周一前 10 日内的最近共同日期。利率以百分点表示，按 30 减 2 得 slope，2×10 减 2 减 30 得 curve，short 为 2 年；三项周差为当前值减上一个日历周一的可见值。先算周差再统一四舍五入到小数 10 位。

每个周一都要求前 28 天至后 7 天完整，ret 与 rv 分别为近 7 天日对数变化和、ln(日对数变化均方根)，ret4 及 rv4 为对应 28 天。风险标签 risk 为随后 7 天的 ln(日对数变化均方根)，up 为 risk 严格大于 rv 的指示。S 用 rv、dshort、dslope，C 用 ret、rv、dshort、dslope、ret4、rv4、short、slope。各加 curve 和 dcurve。岭惩罚 4，训练总体标准差，小于 1e−12 用 1，截距免罚，up 截到 [0.01,0.99]。U 为训练均值。至少 78 行，训练标签终点严格早于原点。原样本只用结束日 ≤2025-09-04 的行。迁移只用 28 天特征基点 ≥2025-09-04，固定全部两腿期数据训练，不引入任何三腿标签，不合并为独立样本。迁移与原段分别核对。

每项主样本相对 S、C 的 MSE 或 Brier 改善 ≥1%，风险还须 MAE 改善，过半原点年改善，胜 U（up 另胜常数 0.5），删与任一年相交的原点至终点窗口、去两行、删联合贡献最大的两个不重叠连续四行段后仍正。日期统一按每周星期日的自然年统计年度，删年时按起始星期日至终点所在星期日的区间。迁移 C 与 S 相对各自原模型均须主误差改善。原样本至少 100 行、3 年，up 需正负各 30；迁移至少 30 行。主段 p 按 freeze430 重置 default_rng(20261214)，循环 4、13 周块，19,999 次单侧，按 33 项探索 × 2 对手 × 2 长度 =132 倍校正，均 ≤0.05。支持不足 BLOCKED，其他失败 REJECTED，全部通过至多 HISTORICAL_LIMITED。
