# MS109b 币安实仓每日续账

定时检阅使用 `Z8.MS109b-continuation@0.1.0`。起点是 `Z8.MS109b-takeover@0.1.0` 的一次性收据，后续按纽约共同日延续 MS109b。用户仅授权读取、核对和生成检阅。原 MS109b 的独立账本、其他策略和影子任务均不改动。原版状态须如实列示，不能用接管链补写其历史。

## 工作区增量

- [数学规则](../docs/策略数学引擎.md#ms109b-每日接管续账)
- [首次接管说明](../reports/z3/ms109b-takeover-v0.1.0.md)
- [逐日审批和核验](../tools/soxs_template/z8_ms109b_continuation.py)
- [SV44-live 行情延伸](../tools/soxs_template/z8_ms109b_continuation_market.py)
- [月检行情衔接](../tools/soxs_template/z8_ms109b_continuation_month.py)
- [独立性与边界测试](../tools/soxs_template/test_z8_ms109b_continuation.py)

须使用本机已有登记和冻结行情环境。增量不含实际账户、凭据、私有收据或原研究环境。禁止向外部发送这些数据。

## 日常检阅

在 Quant 根目录设置 NumPy 1.26 环境和 UTF-8，保留 Python 断言。读取 runbooks/core-order-guard.md、runbooks/ms109b-official-review.md。先更新和验证上游 Z3 共同日。纽约实际常规收盘和当日加密 UTC 20:00 均已完成才决策。先核实首期接管和连续链。

```powershell
python -B -m tools.soxs_template.z8_ms109b_official verify
python -B -m tools.soxs_template.z8_ms109b_takeover verify
python -B -m tools.soxs_template.z8_ms109b_continuation verify
```

如果连续链已到最新共同日，只更新实盘对账。休市不得新建决策。如果连续链只缺相邻一天且首期收据、摘要、上游均核实，执行下列步骤。不得再次 adopt。

```powershell
python -B -m tools.soxs_template.z8_ms109b_continuation_month
python -B -m tools.soxs_template.z8_ms109b_direction
python -B -m tools.soxs_template.z8_ms109b_continuation_market
python -B -m tools.soxs_template.z8_core_order_review capture MS109b
python -B -m tools.soxs_template.z8_core_order_review check MS109b <本次快照>
python -B -m tools.soxs_template.z8_ms109b_age
```

月检入口在已覆盖的月份调用原 signals。后续用首个真实共同收盘与其前 105 期同口径的价格，校验日期与工具身份后才参与排序，不沿用上月旧价格。半导体入口延伸两档行情并核对原有 1,313 行。首次接管没有下一期自动执行能力。续账程序读取已核实的持仓、成交、实际仓龄，从首期继承滚动申请记忆、第三仓额度、增强、仓龄保护、恢复和 V7 净结转。策略资格从市场计算，库存仅用于扣减、审批、风险和净缺口。

逐单核对成交金额、数量、终态和在途后，再用本分支的 append。该入口内置双核心 guard.review 和写入前复验，只写入独立 continuation-v1 目录。禁止写入原策略的 official-v1。用经核准的七腿有符号权重乘实际权益除以币安标记价生成目标数量文件，含零目标和交易所数量步长。必须用同一新快照复核净额。

```powershell
python -B -m tools.soxs_template.z8_ms109b_continuation append <已核快照>
python -B -m tools.soxs_template.z8_ms109b_continuation verify
python -B -m tools.soxs_template.z8_core_order_review net MS109b <已核快照> <本期数量文件>
```

## 检阅边界

- 目前支持第三仓实际空仓且无该仓在途。已有第三仓、数据断链、盘后新增成交导致仓龄无法对齐、未覆盖的新工具许可或半导体资金事件等情况，须专项复核，报告缺口并保留实际义务。严禁绕开守卫、跳日、用其他策略的目标或旧收据代填。
- 月检前 BZ 暂不建仓，首个月检后也须人工确认。分列模型目标和执行约束，不把暂缓视为成交或调拨，未用预留不自动转入双核。
- 08:00 前按本版相邻权重和实仓核实 345 及原生条件，已过首挂不补挂。原晴雨和其他版本的委托意图不能叠加到本版净额。报告中明确 review_pending 和 submission_approved。只读收据不产生交易权限。
- 资格、持仓、不同路径证据分开。原版历史压力超限、过拟合及集中度风险不因续账而解除。每次执行须另行明确授权。
