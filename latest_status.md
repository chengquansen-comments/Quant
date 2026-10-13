# Bit浪浪｜实时模拟盘状态

**PAPER ONLY / NO REAL ORDER / 绝无真实下单权限**

- 最近数据同步UTC：尚未执行市场采集
- 策略版本：\`bitlanglang-paper-C-P2-P8-v1\`
- 当前状态：**HALTED**
- 观察池：无
- 买点二/其他日线候选：无
- 当前持仓：空仓
- 已完成模拟交易：0
- 初始模拟资金：10000.00 USDT（纯模拟）
- 当前按最近已处理Mark计权益：10000.0000 USDT
- 单份合约资金：3333.3333 USDT
- 两份外部储备：6666.6667 USDT
- 当前资金档位：0
- 观察到的最大权益回撤：0.0000%
- 最后标记价日期：无
- 错误或风险阻断：PAPER_FATAL_RUN_EXCEPTION: MarketError: BINANCE_PUBLIC_DATA_UNAVAILABLE https://fapi.binance.com/fapi/v1/time HTTPError: HTTP Error 451: 
- 可追溯哈希账本事件：2

## 运行边界

- 数据源：Binance公开Spot完整UTC日K全市场排名，Binance USD-M合约5m与Mark，Binance已结算Funding。
- 决策规则：冻结历史P2/P8代理的三项选币门槛、30日观察池、三类买点、下一5m开盘模拟、两档3R、最高5倍及Mark止损。
- **只有实际新5分钟K线窗口才可能开仓；延误的数据只用于恢复持仓和拒绝入场，不能伪装已经成交。**
- GitHub Actions cron不是实时服务保障，存在拥堵延迟和停跑风险；若需长期5分钟可靠采集，必须迁至常驻主机。
- 本系统没有真实盘口、真实交易所账户、真实挂单或清算; 结果不代表实盘可获得收益。
- 如果状态为HALTED，必须核查缺失Mark、费率或余额，再经人工审批修复；**程序不会自动解锁**。
