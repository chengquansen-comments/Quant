# Z3.02 分仓趋势与 Z2 杠杆压力审计

2021-10-06 至 2026-12-10，1301 个共同收盘，双成本。早期含代理，原生重叠从 2026-07-29 起。趋势版沿用 60 日有效样本门槛和 20 日分腿趋势，只在同仓内倾斜。10、20、30 表示调整强度，未直接提高本金。双仓三档净值与上轮逐日对账。单仓用零调整屏蔽另一仓。额外成交按同标的净额扣费，不能归属单腿的损益单列敏感性。

## 结论

加密单仓 30% 主成本年化 244.70%，最大回撤 25.18%，Calmar 9.716。压力成本年化低于基准，晚一天执行的双成本 Calmar 回落到 9.418／7.994。V7 单独倾斜三档均落后。趋势族局部 PBO 八块 32.86%，六块 30%。九个版本未通过。

恒定放大按 Z2 扣费后每日净收益放大，额外名义漂移按 10／30 基点扣费。主表假设超额本金无额外融资费，另对超额部分按年息 5%、10% 测算。恒定放大的同敞口恒定对照就是自身。局部 PBO 八块 0%，六块 10%，仅描述同一个策略的四个高度相关倍数。分族扩展训练的选择窗口为预热后 504 收益，每 126 收益重选。四档倍数独立前瞻、完整试验族和独立事件证据不足。补充延迟实验按前一天权益定本次目标金额，1.02、1.05 倍在压力成本下低于正式 Calmar。

## 极端行情

前收净名义按 BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY 排列。联合冲击为四币各 −30%、SOXS +30%、SOXL −30%、SPY −10%。更严重档为四币各 −40%、SOXS +45%、SOXL −45%、SPY −15%。按冲击后总名义的 10% 假设维持保证金。主成本联合冲击最差在 2025-07-30 的持仓，按原版及四个倍数的剩余缓冲分别为 9.92%、8.12%、5.41%、0.91%、−3.60%。更严重档原版也出现缓冲不足。这是假设性静态跳变，超过本金的损失为未截断线性估值，实际强平时点与损失待逐合约验证。

四种长度各一万条配对重采样，抽取已实现净收益块，未在合成行情重建底层信号。历史净值回撤与假设跳变分开披露。

## 证据

- [双成本全表](report.md) · [分块、极端行情、分窗与验收](results.json) · [逐日净值及名义](ledger.json) · [主协议](protocol.json) · [主程序](../../../../../tools/soxs_template/z3_trend_leverage.py) · [HTML](../../backtest_catalog/z3-trend-leverage_20261219/backtest.html) · [绑定](../../backtest_catalog/z3-trend-leverage_20261219/backtest_record.json)
- [金额滞后专项](../z3-scale-delay_20261219/report.md) · [结果](../z3-scale-delay_20261219/results.json) · [协议](../z3-scale-delay_20261219/protocol.json) · [程序](../../../../../tools/soxs_template/z3_scale_delay.py) · [HTML](../../backtest_catalog/z3-scale-delay_20261219/backtest.html) · [绑定](../../backtest_catalog/z3-scale-delay_20261219/backtest_record.json)

在具备冻结输入的工作区依次运行 `python -X utf8 -m tools.soxs_template.z3_trend_leverage` 和 `python -X utf8 -m tools.soxs_template.z3_scale_delay`。
