# 美股行情与十大交易系统日报（严格原始MD）

工作流：**US Daily Market Evidence**，每个UTC周一至周五23:30执行（美东夏令时19:30、冬令时18:30），支持手动运行和推送变更后回归验收。需核对美股节假日与早收市数据。

## 采集状态

- Alpaca SIP：此前18只标的、650自然日、30天分片成功验收；一轮端到端数据采集成功不等于长期稳定。
- 每只股票单独请求、每30天分片、自动分页、校验OHLCV与最新日期。
- 每个美东交易日17:00之后才允许包含当日日K，避免收盘前的部分数据被写作已完成收盘。
- 只输出中性行情数据；此前将20/55日突破和放量自行组合的候选买入标记已移除，因为无法证明来自原始MD。

## Secrets

GitHub Settings → Secrets and variables → Actions：`APCA_API_KEY_ID`、`APCA_API_SECRET_KEY`。切勿将凭据提交至代码或日志；曾在聊天中透露的凭据应轮换。

## 日报与来源门禁

原始文件路径：`us_daily_pipeline/source/top_10_trading_systems.md`。目前该文件**缺失**；十套策略名称来自先前二次摘要，不能替代原始MD全文。

在原始MD到齐、逐条规则确认、原文SHA256固定、策略代码开发和独立测试完成之前，正式交易信号全部保持 `NOT_VERIFIED`，禁止交易执行、胜率及收益宣称。

执行：

```bash
python -m unittest discover -s us_daily_pipeline -p 'test_*.py' -v
python us_daily_pipeline/alpaca_collect.py
python us_daily_pipeline/daily_report.py
```

输出至 `us_daily_pipeline/output/`：

- `alpaca_audit.json`：SIP数据完整性；`*.csv`：标的日线。
- `daily_audit.json`：数据门禁、策略来源状态、交易信号是否开放。
- `strategy_results.json`：各策略×各股票共180个来源验证状态（默认18只股票）。
- `daily_report.md`：中文日线证据日报；原文缺失时明确说明「无法验证信号」，**不能误写为今日没有机会**。
- `alpaca_permission_probe.json`：历史SIP/IEX权限对照。

`indicators.py` 只提供显式参数的指标数学函数，并不授权任意策略交易条件。

## 路线与真实门禁

| 阶段 | 状态 |
|---|---|
| SIP采集与首轮验收 | 通过 |
| 十套原文策略卡 | 模板已建立，待原始MD逐条核对 |
| 数据完整性及指标原语 | 已开发，自动测试 |
| 十套原文策略执行器 | 未完成，不得启用 |
| 历史策略回测 | 阻断：原始规则未确定 |
| 每日Markdown证据报告 | 已开发，不能输出买卖信号 |
| 生产交易信号日报 | 未达标，需原始MD和规则验收 |

GitHub Actions绿色只代表代码测试、数据采集、证据报告执行成功，**不代表原始十大策略实现或回测达标**。
