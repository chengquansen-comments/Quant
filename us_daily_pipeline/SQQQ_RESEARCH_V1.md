> **历史探索对照，不是用户的 SOXS「半导体 v12」策略。** v1.0 使用每日双向固定比例再平衡，与用户明确指定的**周度非对称补空、上涨不自动回补、周线风险减仓/延迟恢复**不同。正式 SQQQ 策略见 [SQQQ_V12_WEEKLY_PARITY.md](SQQQ_V12_WEEKLY_PARITY.md)；v1.0 不能作为正式仓位或交易信号依据。

# SQQQ 做空策略研究｜v1.0（研究基线，非交易）

## 目标与隔离

基于《半导体 v12》方法研究 SQQQ 长期空头：先做静态仓位、重大回撤及收益归因，再研究可事前识别的趋势/宏观/反转信号，最后做同 RMS 风险预算和 walk-forward。**绝不迁移 SOXS v1.9 冻结参数或修改 SOXS 工程/日报/交易权限**。

- GitHub: `chengquansen-comments/Quant`，独立 `us_daily_pipeline/sqqq_research.py`。
- 共用唯一 Alpaca 采集器 `us_daily_pipeline/alpaca_collect.py`、原有 SIP 密钥，调用新的标的集合 `SQQQ,QQQ`；不开发第二套 HTTP 数据接口。
- 研究可获取的 Alpaca SIP 历史从 **2016-01-04** 起（SQQQ 成立于 2010-02-09；**2010—2015 年数据不在 Alpaca SIP 覆盖范围，不得声称覆盖成立以来全部历史**）；历史一次性拉取共用采集器输出 `output/sqqq/SQQQ.csv`、`QQQ.csv` 及 `alpaca_audit.json`，后续分析仅读入内存，不创建第二份价格 CSV。
- 专属 GitHub workflow: `.github/workflows/sqqq-research-baseline.yml`。与原美股 18 标的/三标的 SOXS 严格隔离。不修改原定时日报。
- `orders_enabled=false`；无实盘仓位查询、无自动交易、无策略冠军升级。

## 当前研究合同

1. **严格源门禁**：Alpaca、SIP、`adjustment=split`、`status=PASS`、恰好两只 ETF、XNYS 日历完整性、相同开盘交易日、数量/最后收盘价复核、拆股复权、非未完成交易日。无 IEX/Yahoo 静默降级。
2. **静态目标敞口**：0%/20%/40%/50%/60%/80%/100%；以上为实验比例，非建议仓位。
3. **数据与交易时点**：用每个完整交易日开盘价作为理论调仓和盯市时点，跟踪开盘到下一开盘的空头持仓；期末按开盘价平仓。v1.0 没有动态信号或预测，不涉及未来数据。
4. **简单账本**：单位初始权益，交易费按开盘空头名义金额变化收取（入场、调仓、平仓），借券费按交易日之间自然日累计；不把普通价格下跌错误地乘以 3 次。
5. **成本情景（全部【新增研究假设】）**：交易每边 0/15/30 bp；年借券费 0%/5%/15%，构成 3 个联合情景 ×7 个仓位，共 21 组；不是实测券商费率。
6. **评价指标**：CAGR、MDD、Calmar、年化实现波动率、最差连续五个交易时段损益、CDaR95（历史最差 5% 峰谷回撤的均值）、2020/2022/2025/2026 事件分窗。
7. **路径分解（仅探索）**：QQQ 开盘到开盘变动构建理论每日 -3x 序列，与 SQQQ 开盘价表现对照；并不等同 NDX 指数 NAV 每日目标或精确的衍生品波动损耗归因。

## 关键限制：不得将 v1.0 作为可实现的经济回测

**`adjustment=split` 价格无法覆盖 SQQQ 现金分配。** 做空者应付基金除息/分配款，单凭拆股调整日K会夸大做空收益。当前没有完整历史分配事件/除息日处理，输出强制标注：

- `status=PASS_PRICE_ONLY_RESEARCH`
- `economic_performance_verified=false`
- `alpha_claim_allowed=false`
- `dividend_cashflows=MISSING_SHORT_SELLER_DISTRIBUTION_LIABILITY`
- `stock_borrow_availability=UNVERIFIED_HISTORICAL`
- `automatic_orders_enabled=false`

借券费情景不是券商实时借券费，且未计真实出借可用性、短券召回、保证金强平、融券所得收益率及实际滑点、盘中盯市风险。历史静态回测为**事后描述**，并非独立 OOS。SOXS 的冻结 v1.9 不受此研究影响。

## 分阶段验收

| 阶段 | 交付门禁 |
|---|---|
| v1.0 | 合规来源历史 SIP 真实采集 PASS + 21 组价格代理统计 + 单测 PASS，绝不宣布可交易 |
| v1.1 | 引入经独立校验的 SQQQ 历史分配事件、除息现金账本，成本压力/真实借券费场景、拆股事件独立复核 |
| v1.2 | 2020、2022、2025 等事件回撤归因、峰值与修复时长、理论预判边界 |
| v1.3 | QQQ 10/30 周、20/200 日趋势及仓位状态；信号当日完成后下一开盘执行 |
| v1.4 | VIX、利率、信用、金融条件、日元/美元等，必须遵守真实发布日期/vintage 与延迟 |
| v1.5 | 暴涨后反转、风险预算、同 RMS 基线对照；分别做 50% 与 60% 等风险敏感性 |
| v1.6 | Walk-forward、成本/滞后/安慰剂、多周期稳定性；只有确认增量 Alpha 才入 champion |
| v1.7 | 冠军冻结，生成研究日报，默认仅监控，无自动下单 |

## 本地执行

```bash
python -m pip install 'exchange_calendars>=4,<5'
python -m unittest discover -s us_daily_pipeline -p 'test_sqqq_research.py' -v

# 使用原采集器（需原有 GitHub Secrets；本地不要打印凭证）
US_SYMBOLS=SQQQ,QQQ US_OUTPUT_DIR=output/sqqq \
US_START_DATE=2016-01-04 US_MIN_BARS=2600 \
python us_daily_pipeline/alpaca_collect.py

python us_daily_pipeline/sqqq_research.py
```

该历史拉取需遍历 2016 年以来的 30 自然日分片，可能受 SIP 权限与 API 速率限制。**CI 单测绿不等于 Alpaca 真实采集 PASS；成功产出 21 组价格代理统计也不等于已证明 Alpha。2010—2015 年数据因 Alpaca 不覆盖，单独列为历史覆盖缺口，不允许使用其他行情源静默补齐。**

参考基金发行方：ProShares SQQQ 官方说明，基金目标为 Nasdaq-100 每日 -3 倍，成立日期 2010-02-09。
