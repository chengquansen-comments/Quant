# Z2 活动挂单规则 · 加密开盘余量改单

Z2 v1.3.0 仓位检阅启用用户选定的 `z2-crypto-short-vol-open-reprice-half@0.1.0`。两仓在北京时间 08:00 采用三日振幅 ×1.5 首挂。每日 05:20 的检阅直接给出首挂价格、方向、数量、有效期，以及加密当日的开盘检查时间和 0.50% 参考价。

| 子仓 | 08:00 偏离 | 美股常规开盘 | 到期 |
| --- | --- | --- | --- |
| 加密 | 三日波动 ×0.18，限于 0.10%–0.60% | 仅重报价已经核实的原单未成交余额，相对原信号收盘标记价偏离 0.50% | 次日北京时间 08:00 |
| 晴雨 V7 | 三日波动 ×0.30，限于 0.25%–1.00% | 保留原限价 | 下一纽约常规盘收盘 |

加密买价向下、卖价向上偏离并按交易步长取整；有实时双边盘口时，建议限价保留被动属性。美股休市日保留加密原价。原单已全成、无已核实的原首挂或错过该次纽约常规开盘时，无可改单。每日真实委托仍按当次授权核对实仓、在途和即时盘口。到期撤销未成交余量，下一个有效日线目标按最新库存重核。

回测中这一档的组合累计收益为 13.294%／13.087%，在同窗四档中最高。保留原价为 13.173%／12.973%。去掉贡献最大周后，改单档的双成本相对终值均约为 −0.021%。 [完整双成本回测](../../data/local/soxs_template/research/z2-crypto-short-vol-open-reprice_20261211/README.md)

## 工作区复核

运行 `python -X utf8 -m tools.soxs_template.z2_review_orders --orders-json <本次检阅.json>`。预报沿用 `as_of` 与 `orders` 接口。开盘当次复核可另给 `working_orders`，每笔提供 `symbol`、`side`、`order_id`、`signal_date`、带时区的 `submitted_at`、`original_quantity`、`executed_quantity`、`status`、`time_in_force`、`price`、`reduce_only` 及 `verified_original`。只有交易所原单与已核对的 08:00 策略委托一致时，才标记 `verified_original`。工具只读，另行授权下的撤改遵循交易所订单状态和项目根约束。

- [活动报价登记](../../data/local/soxs_template/research_champions/active_z2_review_execution.json) · [原保留限价的历史登记](../../data/local/soxs_template/research_champions/Z2-execution-3d-range-hold-v0.1.0.json)
- [报价与余量核对入口](../../tools/soxs_template/z2_review_orders.py) · [策略数学规格](../../docs/策略数学引擎.md)
