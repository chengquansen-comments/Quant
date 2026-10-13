# Bit浪浪 P9｜历史合约可交易性、保证金与额外成交摩擦｜冻结研究规范

**研究目标：P2/P8完整历史真实币池的风险归因，而不是调形态阈值提升收益。P6人工标注按用户要求跳过。**

## 0. 冻结基线

2023-01-01—2026-09-30连续1,369天，原P2已执行92笔、47种历史真实USD-M山寨合约。P8验证了Binance官方54份月度资金费率，380—385次历史结算，全周期费用入账后账户总收益约+61.66%，逐日回撤约-39.62%。选币/三门槛/买点、5分钟拐点、两档止盈、止损位置、动态≤5x、原MD三分隔离资金全部不动。

## 1. 什么可以由官方归档证明

对47种历史合约分别按**Binance Data Vision官方USDⓈ-M历史5m月度文件索引**查询首个可用月份。逐笔核对原92笔入场时已存在历史归档，并确认原持仓区间的交易5m数据、实际成交量、Mark Price 5m数据完整。

- 官方归档格式：`https://data.binance.vision/data/futures/um/monthly/klines/{SYMBOL}/5m/{SYMBOL}-5m-{YYYY-MM}.zip`
- 历史全部合约索引：`https://s3-ap-northeast-1.amazonaws.com/data.binance.vision` 的S3 ListObjectsV2，不能只查询当前上市币种。
- **重点边界**：此举可证有归档及当时5m市场成交，但**不证明**历史任意时刻的合约`exchangeInfo.status=TRADING`、是否停牌、能否新开仓；没有历史状态快照/公告时必须报`false`，不得冒充历史“上市资格全面通过”。

## 2. 强平检测的严格边界

Binance官方USDⓈ-M强平规则依赖Mark Price、合约账户可用保证金权益、真实当时维持保证金率(MMR)及对应的maintenance amount/cum。

参考官方文档：
- https://www.binance.com/en/support/faq/detail/b3c689c1f50a44cabb3a84e663b81d93
- https://www.binance.com/en/support/faq/detail/360033525271
- https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Notional-and-Leverage-Brackets

`/fapi/v1/leverageBracket`是需账户签名的**当前用户数据接口**，不能获得每个合约2023—2026年真实历史等级。故在历史官方档位未复原之前，MMR=0.5%/1%/2.5%/5%/10%均仅作为**研究压力等级**，不当作真实风险参数。

逐根5分钟Mark最低价计算原P8持仓剩余张数、已实现部分止盈净收益、已支付真实官方资金费率及进入合约本金的手续费，再与MMR下假设维护保证金金额比较。忽略真实maintenance amount时是偏保守的简单风险模型。区别“离场前K线”与“包含离场K线”，因为离场K线内高低发生先后不可见。**任何触及只能称潜在穿透，绝不能声称交易所实际已强平。**

## 3. 订单成交滑点压力测试

原P2已设每侧10bp，双边共20bp执行成本研究代理；追加假设每侧0/10/25/50/100bp，直接加入每笔实际模拟开仓和减仓/止损的成交成本，正式资金费率仍实时入账。

整个1369日资金账本逐笔重跑，包括外部储备账户亏补、盈利划转、资金翻倍档位，并记录模拟交易是否因储备不足、资金阶梯变化而改变。**这不是从P8终值减一个简单滑点总和，也不是基于历史真实订单簿校准的冲击成本。**

结果不能拿来事后改变P2形态阈值或声称独立Alpha，只用于识别交易成本敏感度、真实历史档位缺失的风险边界。

## 4. 生产准入门槛和后续

未取得**当时合约可新开仓状态 + 各合约真实历史维持保证金档位/强平机制 + 真实盘口可执行成交**三项证据，`NO_LIVE`不能解除。P6的人为形态准确率未评估，不能宣称分类器已被人工验证。

脚本：`p9_contract_liquidation_cost_stress.py`、`test_p9_contract_liquidation_cost_stress.py`，CI `.github/workflows/bitlanglang-p9-contract-risk.yml`。P9运行将在报告中逐币提供官方S3对象索引和逐笔Mark风险审计。
