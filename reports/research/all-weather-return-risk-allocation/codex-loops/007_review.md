# AW-RR-LOOP-007 · RR-3 独立复核

**三项配置价值检验均为 FAIL，整体裁决 NOT_SUPPORTED，007 收口。** 相对最大 Sharpe（SR），SO 和 CDAR 的年化差为正，校正区间跨零，直接检验为 INSUFFICIENT。CVAR 的点估计为负，直接检验为 FAIL。三者在 10bp、20bp 下均落后于母本 B（S95-RB40@1.0.0）。独立复算与执行裁决一致。[冻结研究单](007_plan.md) · [执行证据](https://github.com/chengquansen-comments/Quant/blob/5b75b3f1582cfd55d91f4b28890ce18f022d9a6e/reports/research/all-weather-return-risk-allocation/codex-loops/007/report.md)

## 从月末信息重建目标

核对执行提交 `5b75b3f1582cfd55d91f4b28890ce18f022d9a6e` 中的 20 份工件及研究单。研究单和版本表与预注册提交 `4d7e2992dae88dc53e23196509cc62a4f9599d72` 逐字节一致。按 RR-2C 清单核对上游输入，并从七资产开收盘总回报面板重算 DBC 保护、210 日收缩协方差、股票 Euler 份额和预期超额收益。198 个月有完整 756 日预测历史，前 24 个月用冻结先验。[输入](007/inputs.json) · [预测核验](007/forecast_check.csv)

按每个月末已知数据枚举 1,743 个格点。追加 B 前合格数最少 29、中位 169、最多 307。将 B 放在同分选择首位，分别重算 SR、SO、日尾损约束和路径回撤约束。222 个月的 1,110 个目标、保护前后权重、格点编号和约束筛选数量全部吻合。核对每个目标最差 11 个损失日及最深 11 个回撤日。[逐月目标](007/monthly.csv) · [尾部日期](007/tail_days.csv.gz)

## 账户与统计检验

按实际成交股数与开盘价重算风险腿成交额、BIL 划转和费用，用持仓及 BIL 份额逐日估值。25 个账户共 5,995 条成交、116,350 个日净值点，最大净值绝对误差小于 0.000001 美元。五种成本与时钟下，B 均对回原账本。用 63 日同步循环区块、种子 7007、10,000 次重抽样和三项 Bonferroni 校正重算区间。下表为净年化差，单位为百分点。[日账本](007/daily.csv.gz) · [成交](007/orders.csv.gz) · [配对比较](007/contrasts.csv) · [区间](007/bootstrap.csv)

| 路径 | 10bp 对 SR | 对 SR 家族 95% 区间 | 10bp 对 B | 10bp 等波动对 B | 20bp 对 B |
| --- | ---: | ---: | ---: | ---: | ---: |
| SO | +0.2428 | [−0.6792, +1.1149] | −0.6575 | −0.1827 | −0.8061 |
| CVAR | −0.0102 | [−0.3555, +0.3999] | −0.9105 | −0.4494 | −1.0549 |
| CDAR | +0.3504 | [−0.7570, +1.6965] | −0.5499 | −0.0916 | −0.7051 |

三项相对 B 均只有早段为正，分别剔除最大正贡献自然年、压力窗后仍为负。两档日 ES95 均达标，SO 和 CVAR 两档最大回撤均越线。CDAR 的 10bp 净年化为 7.8027%，最大回撤为 14.7841%，比 B 收窄 0.4293 个百分点，年化换手从 2.60 倍升至 4.06 倍。相对 SR 的回撤改善为 1.8030 个百分点，解释范围限于本轮共同可行域与已见历史。[账户指标](007/comparison.csv) · [分段](007/periods.csv) · [剔除](007/leaveouts.csv)

## 尾部集中与停止条件

SO、CVAR、CDAR 相对 SR 分别改变 73、28、71 个月的目标，合并后为 44、14、23 个连续事件。三者最大正贡献事件分别占正贡献总和的 11.54%、47.77%、30.06%。CVAR 和 CDAR 分别排除 7,461 和 23,952 个格点月。CDAR 有 113 个月的 11 个最深回撤日来自同一段回撤，最大单次事件平均占 85.09%。重复的 210 日窗口还会重复包含相同历史冲击。CDAR 的防御取舍保留为历史观察，正式候选为空。结束本轮，冻结的格距、窗口、风险水平及目标函数搜索到此为止。[事件支持](007/event_support.csv) · [集中度](007/constraint_concentration.csv) · [逐项裁决](007/result.json)

## RR-5 前置条件

**AW-X 已完成 X1 研究交付验收，整条研究线的独立验收尚未齐备。RR-5 的正式 2×2 归因暂缓。** 原规划要求先完成 AW-X 独立验收。X1 的正式裁决接受了研究交付，保留 A0，A1–A4 为暂定，A5 被拒，A6 仅供诊断。X1 可供引用和核账。核查研究登记提交 `4d57a06748bdc06ff234e0f03638d0ef91086c29`，当前 AW-X 阶段 X2 的状态为 `RESULT_READY`，仍待独立复核，主候选为空。[原规划](../next_experiment_protocol.md) · [X1 验收记录](https://github.com/chengquansen-comments/Quant/blob/d957e9a2380aaf9b6f00583a4820d200d73d5820/research_hub/projects/ai-all-weather/tasks/x1-qqq/reviews/aw-x-x1-planning-review-20261211-v1.json) · [AW-X 状态](https://github.com/chengquansen-comments/Quant/blob/4d57a06748bdc06ff234e0f03638d0ef91086c29/research_hub/projects/ai-all-weather/chains/all-weather-excess-return/status.json)

下一步先核对 X2 的固定证据并补齐独立裁决，明确可供归因的股票组对照和适用范围。之后再冻结股票组与配置方法两因素的四个版本、共同资金、成本、时钟和交互判据。研究交付验收与正式策略晋级分别登记。
