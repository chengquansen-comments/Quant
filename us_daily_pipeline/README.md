# 美股行情与十大交易系统日报（严格原始MD）

工作流：**US Daily Market Evidence**，每个UTC周一至周五23:30执行（美东夏令时19:30、冬令时18:30），支持手动运行和推送变更后回归验收。需核对美股节假日与早收市数据。

## 采集状态

- Alpaca SIP：此前18只标的、650自然日、30天分片成功验收；一轮端到端数据采集成功不等于长期稳定。
- 每只股票单独请求、每30天分片、自动分页、校验OHLCV与最新日期。
- 每个美东交易日17:00之后才允许包含当日日K，避免收盘前的部分数据被写作已完成收盘。
- 只输出中性行情数据；此前将20/55日突破和放量自行组合的候选买入标记已移除，因为无法证明来自原始MD。

## Secrets

GitHub Settings → Secrets and variables → Actions：`APCA_API_KEY_ID`、`APCA_API_SECRET_KEY`。切勿将凭据提交至代码或日志；曾在聊天中透露的凭据应轮换。

## 原文与新增规则

- 原文：`source/top_10_trading_systems.md`，SHA256固定，全文不修改。
- 注册表：`strategy_registry.json`，十套策略每条均追溯到原文引用。
- **研究参数集**：`supplemental_assumptions_v1.json`，所有88个研究参数按 `原文明确`（6项）、`原文示例`（5项）、`新增假设`（77项）标记。
- 每策略完整对照：`strategy_rules/01_sepa.md` 至 `10_mean_reversion.md`。
- 版本化中文说明：`补充规则与阈值_v1.0.md`。
- 策略筛选：`supplemental_research.py`，仅研究候选；须独立数据校验与历史研究后才能谈交易能力。
- 原始原文涉及财报、机构持仓、订单流及主观形态而缺数据的部分，不能由日K代理信号冒充已经验证。

## 执行

```bash
python -m unittest discover -s us_daily_pipeline -p 'test_*.py' -v
python us_daily_pipeline/alpaca_collect.py
python us_daily_pipeline/daily_report.py
python us_daily_pipeline/historical_event_study.py
python us_daily_pipeline/market_relative_study.py
```

生产调度：GitHub Actions `US Daily Market Evidence`。独立CI：`US Daily Source Gate Tests`。密钥只在Actions Secrets。

## 报表及审计交付

输出位于 `us_daily_pipeline/output/`：

- `alpaca_audit.json`：SIP 数据完整性；`*.csv`：历史日K。
- `daily_audit.json`：原文/参数SHA256、参数来源计数、信号门禁、候选数量。
- `strategy_results.json`：默认180条「10套×18股票」研究结果，包含事实与缺失证据。
- `research_candidates.json`：经新增参数筛选的研究候选，不等于可下单信号。
- `daily_report.md`：可审计的十套策略中文每日研究日报。
- `historical_event_study.json` 与 `historical_event_study_events.json`：逐个信号1/5/10/20交易日历史后验事件研究。
- `historical_event_study.md`：研究摘要及全部重要限制。
- `market_relative_study.json`/`.md` 与 `market_relative_events.json`：同日期、同方向SPY对照及5/15/30bp单边成本压力测试。
- `alpaca_permission_probe.json`：历史SIP/IEX权限对照。

## 研究边界

1. **原始MD明确规则与新增假设严格隔离**：不能称新增参数是原版策略或最优参数。
2. **事件研究不是策略回测**：信号日收盘后才形成，假设下一交易日开盘建立研究仓位，到固定未来持有期的收盘结束；不模拟资金配置、完整退出、组合CAGR、最大回撤与真实成交。
3. 同股票同策略多个交易日会产生重叠候选；事件研究另列非重叠敏感性指标，依然不能视为独立真实交易。
4. 历史时间的后30%为**时间顺序分段诊断，不是真正未接触的独立样本外**。参数是事后设定，禁止称为经过前瞻或独立OOS证明的Alpha。
5. 研究交易成本采用每边15bp的**新增假设**，不等于真实滑点费用。固定18股研究池存在显著样本选择、幸存者及行业集中偏差。
6. 当前仅使用拆股调整的日K，没有完整股息、基本面、机构持仓、订单流、盘口及真实成交数据。
7. 日报任何候选都不会授权下单，`confirmed_signals=0`、`orders_enabled=false`；它们并不意味着市场没有机会，而是生产验证尚未通过。
8. 同期方向调整SPY基准比较是**描述性基准差额**，不是显著性已检验的Alpha；额外输出排除SPY自身、信号去重叠和样本晚段三个敏感性视角。
9. 不能把视频提及的胜率/收益当作已独立验证结论；不能把今日候选与历史表现推断为确定盈利。

## 验收状态

| 项目 | 当前状态 |
|---|---|
| SIP数据采集 | 18只股票已多次运行PASS，后续仍需稳定性监控 |
| 原始MD溯源与88项补充参数 | 已冻结并标记，可独立审计 |
| 十套研究候选筛选 | 已实现并纳入CI，不同于真实买卖信号 |
| 历史固定持有期事件研究 | 18股票真实运行PASS，历史候选977次；非策略组合回测 |
| 同期SPY对照、成本压力分析 | 已加入代码与工作流，待独立CI与真实数据验收 |
| 全市场、独立样本外、完整风控/交易回测 | 尚未完成 |
| 自动交易 | **关闭** |

CI绿色仅证明测试通过，行情Job绿色仅证明指定数据与报告执行通过，均不能证明策略具备可靠Alpha。
