# Z2 收盘后挂单与周末续挂研究 `z2-close-order-execution@0.1.0`

正式参考为 `z2@1.3.0`。SOXS 为其冻结晴雨 V7 的独立原生样本，复用前收授权净目标和原模拟持仓递推。分钟价全越过限价并按对手向成交量 1% 估算成交。相同盘口下的实际排队与 Post Only 受理需要独立成交验证。

| SOXS 方案 | 成本 | 数量完成率 | 目标完成日／授权日 | 已成交锚价和费用 bp | 残余同收盘标价后成本 bp |
|---|---|---:|---:|---:|---:|
| z2-limit-close-hold@0.1.0 | main | 87.7% | 27／31 | -81.3 | +13.2 |
| z2-limit-close-hold@0.1.0 | stress | 87.6% | 27／31 | -61.3 | +30.9 |
| z2-limit-open-only@0.1.0 | main | 42.8% | 18／31 | +19.3 | +403.6 |
| z2-limit-open-only@0.1.0 | stress | 42.8% | 18／31 | +39.3 | +412.2 |
| z2-limit-close-reprice@0.1.0 | main | 87.7% | 27／31 | -76.2 | +17.7 |
| z2-limit-close-reprice@0.1.0 | stress | 87.6% | 27／31 | -56.2 | +35.5 |
| z2-limit-close-reduce-reprice@0.1.0 | main | 87.7% | 27／31 | -79.0 | +15.2 |
| z2-limit-close-reduce-reprice@0.1.0 | stress | 87.6% | 27／31 | -59.0 | +33.0 |
| z2-limit-close-half-hold@0.1.0 | main | 97.1% | 29／31 | -31.1 | -28.5 |
| z2-limit-close-half-hold@0.1.0 | stress | 97.1% | 29／31 | -11.1 | -9.0 |

## 加密周末续挂

周五 UTC20 锚价偏被动 25bp。仅研究周五原生日线目标发生变化的四腿，包含底部规则。全天候原目标变更按每日关闭检查，授权缩小即停止旧委托。周日改单参考周日收盘，报价相对该价更被动 5bp，且成交价保护以周五收盘为限。周末各方案统一用周一 UTC20 标记未穿价的余额。穿价只来自已经工作着的订单之后的每小时实际开盘打印，比例不代表成交率。

| 加密方案 | 成本路径 | 方向 | 候选机会／周末 | 穿价率 | 成交与未成交按共同终点估值 bp |
|---|---|---|---:|---:|---:|
| z2-limit-friday-24h@0.1.0 | main | 全部 | 63／24 | 76.2% | -11.9 |
| z2-limit-weekend-hold@0.1.0 | main | 全部 | 63／24 | 87.3% | +2.5 |
| z2-limit-sunday-reprice@0.1.0 | main | 全部 | 63／24 | 88.9% | +4.1 |
| z2-limit-friday-24h@0.1.0 | main | 减仓 | 27／13 | 74.1% | +36.4 |
| z2-limit-weekend-hold@0.1.0 | main | 减仓 | 27／13 | 88.9% | +39.2 |
| z2-limit-sunday-reprice@0.1.0 | main | 减仓 | 27／13 | 88.9% | +39.3 |
| z2-limit-friday-24h@0.1.0 | main | 扩仓 | 36／18 | 77.8% | -31.2 |
| z2-limit-weekend-hold@0.1.0 | main | 扩仓 | 36／18 | 86.1% | -12.2 |
| z2-limit-sunday-reprice@0.1.0 | main | 扩仓 | 36／18 | 88.9% | -10.0 |
| z2-limit-friday-24h@0.1.0 | stress | 全部 | 63／24 | 76.2% | -3.6 |
| z2-limit-weekend-hold@0.1.0 | stress | 全部 | 63／24 | 87.3% | +11.8 |
| z2-limit-sunday-reprice@0.1.0 | stress | 全部 | 63／24 | 88.9% | +13.5 |
| z2-limit-friday-24h@0.1.0 | stress | 减仓 | 27／13 | 74.1% | +44.3 |
| z2-limit-weekend-hold@0.1.0 | stress | 减仓 | 27／13 | 88.9% | +47.9 |
| z2-limit-sunday-reprice@0.1.0 | stress | 减仓 | 27／13 | 88.9% | +47.9 |
| z2-limit-friday-24h@0.1.0 | stress | 扩仓 | 36／18 | 77.8% | -22.8 |
| z2-limit-weekend-hold@0.1.0 | stress | 扩仓 | 36／18 | 86.1% | -2.6 |
| z2-limit-sunday-reprice@0.1.0 | stress | 扩仓 | 36／18 | 88.9% | -0.3 |

成本为负表示相对锚价有利。SOXS 样本截至 2026-11-18，含 80 个交易日。加密采用四腿原生归档，完整周末评价截至 2026-12-10。阶段研究未重算完整 Z2 组合净值。加密数据缺历史盘口、排队和逐笔成交反馈，故数值只用于筛选待验证的执行窗口。
