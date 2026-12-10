# 失败与暂停登记

- 继承 v2.0 的 162 项单因子与 18 项交互阴性记录。
- 首次运行在登记配置对照时读取了错误的配置键，在产生统计结果前修复。
- 原始 Git 拉取遇到本地 Codex 引用连通性错误。原文由 GitHub 连接器读取并与本地 Git 提交内容逐字节校验。
- M2 的情绪、Google Trends 与不完整的流动性系列待数据可见性和覆盖通过后立项。
- B 只覆盖 1 个完整真实交易所周期。最大贡献周期撤销后的可评估数量见配置结果。

| 试验 | 比较 | 未通过门槛 |
| --- | --- | --- |
| A | 7/DD-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 7/MA365-U | bootstrap、cycle_ablation、cycles、event_ablation、holm、skill |
| A | 7/R0-MA365 | bootstrap、cycle_ablation、cycles、holm、skill |
| A | 7/R1-U | bootstrap、cycles、event_ablation、holm、skill |
| A | 7/R2-DD | bootstrap、cycles、event_ablation、holm、skill |
| A | 7/R2-MA365 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 7/DD+duration-DD | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 7/R2x-R2 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 30/DD-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 30/MA365-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 30/R0-MA365 | bootstrap、holm、skill |
| A | 30/R1-U | bootstrap、cycles、event_ablation、folds、holm、skill |
| A | 30/R2-DD | bootstrap、cycles、event_ablation、holm、skill |
| A | 30/R2-MA365 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 30/DD+duration-DD | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 30/R2x-R2 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 90/DD-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 90/MA365-U | bootstrap、holm、skill |
| A | 90/R0-MA365 | holm |
| A | 90/R1-U | bootstrap、cycles、event_ablation、folds、holm、skill |
| A | 90/R2-DD | bootstrap、cycles、event_ablation、holm、skill |
| A | 90/R2-MA365 | bootstrap、cycles、event_ablation、folds、holm、skill |
| A | 90/DD+duration-DD | bootstrap、cycles、event_ablation、folds、holm、skill |
| A | 90/R2x-R2 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 180/DD-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 180/MA365-U | bootstrap、event_ablation、holm、skill |
| A | 180/R0-MA365 | bootstrap、holm |
| A | 180/R1-U | bootstrap、holm |
| A | 180/R2-DD | bootstrap、cycle_ablation、cycles、holm |
| A | 180/R2-MA365 | bootstrap、cycles、holm、skill |
| A | 180/DD+duration-DD | bootstrap、cycles、event_ablation、holm、skill |
| A | 180/R2x-R2 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| A | 365/DD-U | bootstrap、cycles、folds、holm、separated、skill |
| A | 365/MA365-U | bootstrap、cycles、event_ablation、folds、holm、separated、skill |
| A | 365/R0-MA365 | bootstrap、cycles、event_ablation、holm、separated、skill |
| A | 365/R1-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| A | 365/R2-DD | bootstrap、event_ablation、holm、separated |
| A | 365/R2-MA365 | bootstrap、event_ablation、holm、separated |
| A | 365/DD+duration-DD | holm、separated |
| A | 365/R2x-R2 | bootstrap、cycles、folds、holm、separated、skill |
| A | 730/DD-U | bootstrap、cycles、folds、holm、separated |
| A | 730/MA365-U | bootstrap、cycles、folds、holm、separated |
| A | 730/R0-MA365 | bootstrap、cycles、folds、holm、separated |
| A | 730/R1-U | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| A | 730/R2-DD | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| A | 730/R2-MA365 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated |
| A | 730/DD+duration-DD | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| A | 730/R2x-R2 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| C | 7/MA365+Trend-MA365 | bootstrap、cycles、holm、skill |
| C | 7/Vol30+Trend-Vol30 | bootstrap、cycles、holm、skill |
| C | 7/Down30+Trend-Down30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 7/EWMA+Trend-EWMA | bootstrap、cycles、holm、skill |
| C | 7/R2+Vol30+Trend-R2+Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 7/MA365+Trend-Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 7/MA365+Trend-Down30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 7/MA365+Trend-EWMA | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/MA365+Trend-MA365 | cycle_ablation、cycles、folds、holm |
| C | 30/Vol30+Trend-Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/Down30+Trend-Down30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/EWMA+Trend-EWMA | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/R2+Vol30+Trend-R2+Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/MA365+Trend-Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/MA365+Trend-Down30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 30/MA365+Trend-EWMA | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、skill |
| C | 90/MA365+Trend-MA365 | bootstrap、cycle_ablation、cycles、folds、holm、separated |
| C | 90/Vol30+Trend-Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| C | 90/Down30+Trend-Down30 | bootstrap、cycles、holm、separated、skill |
| C | 90/EWMA+Trend-EWMA | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| C | 90/R2+Vol30+Trend-R2+Vol30 | bootstrap、cycle_ablation、cycles、folds、holm、separated |
| C | 90/MA365+Trend-Vol30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| C | 90/MA365+Trend-Down30 | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| C | 90/MA365+Trend-EWMA | bootstrap、cycle_ablation、cycles、event_ablation、folds、holm、separated、skill |
| B dca | D4-R2-D0 | after_best_cycle、cycles、positive_cycles、terminal_gain |
| B dca | D4-R2-D1 | after_best_cycle、cost_delay_cash、cycles、positive_cycles、terminal_gain |
| B dca | D4-R2-D2 | after_best_cycle、cycles |
| B capital | C5-R2-C1-fixed | after_best_cycle、cycles |
| B capital | C5-R2-C2-DD | after_best_cycle、cycles |
| B capital | C5-R2-C3-time | after_best_cycle、after_largest_event、cost_delay_cash、cycles、positive_cycles、terminal_gain |
