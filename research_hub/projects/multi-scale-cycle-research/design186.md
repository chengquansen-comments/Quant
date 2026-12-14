# R186–187 · RATING-TERM 1.0 · 评级、利率与期限

[Moody’s Baa](https://fred.stlouisfed.org/series/DBAA) 和 [Aaa](https://fred.stlouisfed.org/series/DAAA) 由 Moody’s 提供，经 FRED 取数，长期期限口径。对照 [DGS2](https://fred.stlouisfed.org/series/DGS2) 和 [DGS10](https://fred.stlouisfed.org/series/DGS10)。两级公司债收益率之差不同于 HY−IG OAS、EBP 或结构性信用冲击。R186 用 ALFRED 尝试历史截面复核，不能核实的年份始终为回补代理，不能以简单滞后声称无修订。分报告变化与政策预期代理的关联，核实 DGS2 同期旧档方向差异。

R187 一项历史代理诊断，两个不拼接的 SOXX 时段。2001 年起至 2016-10-12 取 R10 旧 split，2016-10-13 至 2026-10-21 另取数据中心 split。两套各自冷启动，季度初至少 500 行严格成熟标签。仅在各自会话中取四项同日有效的最后 63 个间隔的变化。至少经过两个完整交易会话，在第三个之后的收盘使用，超过 10 个自然日不前填。输入 x=Δ(DBAA−DAAA)，先将短端变化与斜率变化 Δ(DGS10−DGS2) 加在 S=Down 和 C=B 上，再比各加 x。另比无利率原模型和仅加长端变化。目标为同资产五日任一收盘触及 −5%，按 R01 计 Brier。两时段分别报告每年、去最佳两个 28 会话块与剔除 2008 或 2020 全年。每套基线每个时期各改善 ≥1%、胜无利率及长端对手、过半年及任意删年和删块仍正才值得继续补足版本。不能因历史相关性修改信用代理的可见性限制。
