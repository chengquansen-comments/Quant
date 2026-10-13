# Bit浪浪｜替代交易所公开API验收

验收时间（UTC）：2026-10-13T11:56:00.427901+00:00
综合结论：**OKX_FULL_PUBLIC_STACK_REACHABLE**

|交易所|公开接口能力|结果|失败类别|
|---|---|---|---|
| OKX | spot_universe | PASS | - |
| OKX | usdt_swap_universe | PASS | - |
| OKX | spot_utc_daily | PASS | - |
| OKX | swap_trade_5m | PASS | - |
| OKX | swap_mark_5m | PASS | - |
| OKX | swap_mark_now | PASS | - |
| OKX | settled_funding | PASS | - |
| Kraken | spot_universe | PASS | - |
| Kraken | futures_universe | PASS | - |
| Kraken | swap_mark_5m | PASS | - |
| Kraken | swap_trade_5m | PASS | - |
| Coinbase | spot_universe | PASS | - |
| Coinbase | spot_trade_5m | PASS | - |

**仅验证公共 API 连通性及返回结构；不代表交易权限或原 Binance 策略的交易所级等价性。**
OKX 是完整候选栈；Kraken 为部分合约/现货接口探测；Coinbase 仅现货数据探测。
Binance 原有 P2/P8 模拟盘保持 HALTED；禁止跨交易所拼接 Spot/Swap/Mark/Funding，也不自动恢复交易。
