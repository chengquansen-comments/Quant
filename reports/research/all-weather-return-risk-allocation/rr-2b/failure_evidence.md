# RR-2B 各方案裁决

首个固定探索方案 C-COND 等波动年化相对 RB40 为 -0.013pp，相对现金替代 B 为 -0.089pp，相对同平均预算静态对照为 -0.011pp。63 日配对区块校正区间为 [-0.199pp, +0.133pp]。

- **C-COND · rr2b-c-cond@1.0.0**。一级 FAIL，未通过的一级门槛为 equal_risk_positive、cost_20bp、two_segments、both_delays、leaveouts、neighbors、adjusted_positive。历史判断基于 16 个完整部署事件。
- **C-DEF · rr2b-c-def@1.0.0**。一级 FAIL，未通过的一级门槛为 equal_risk_positive、cost_20bp、two_segments、both_delays、leaveouts、neighbors、adjusted_positive。历史判断基于 17 个完整部署事件。
- **C-PREM · rr2b-c-prem@1.0.0**。一级 PROVISIONAL，未通过的一级门槛为 neighbors、adjusted_positive。历史判断基于 16 个完整部署事件。
- **C-TREND · rr2b-c-trend@1.0.0**。一级 PROVISIONAL，未通过的一级门槛为 neighbors、adjusted_positive。历史判断基于 6 个完整部署事件。
- **C-MRC · rr2b-c-mrc@1.0.0**。一级 FAIL，未通过的一级门槛为 equal_risk_positive、cost_20bp、two_segments、both_delays、leaveouts、neighbors、adjusted_positive。历史判断基于 20 个完整部署事件。

趋势信号与原战术动量符号完全重合；这里同时保留原动量规则，因此只能评价附加预算层的边际效果。边际风险直接从同一冻结协方差推导。条件相关性继承 DR-4 的探索性质。长期溢价代理仅用历史超额增长。独立的 RR-2C 收益风险联合评价可检验这些风险信息是否需要收益信息才能产生增量。

AW-ER 沿用 DR-4 依赖清单。正式证据树缺少独立 AW-ER 状态与可核验账本，未据此新增机制。
