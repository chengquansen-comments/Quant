# 历史时点市值（PIT Market Cap）｜数据接入合同 v1.0

> **现状：未接入历史时点市值。** `size_filter_evidence/2026-10-12.json` 是 2026-10-12 收盘后、次日美股开盘前的 Nasdaq **发布时点**横截面，只能筛该交易日观察候选；不能用来证明七月、八月、九月历史市值。

## 首选来源

1. 已授权的 **Nasdaq Data Link 历史市场统计 / Sharadar 历史每日指标**，要求能证明当时发布版本、总普通股市值、证券映射和公司行动。Nasdaq Equities 360 的 `NDAQ/STAT` 涵盖日度市值、股票参考数据、公司行动，但它是商业订阅源。参考：https://data.nasdaq.com/databases/E360
2. SEC EDGAR 的公司 XBRL / Company Facts 是公开 API，可获取披露文件中的股数和备案时间；**不能直接把现在的股数乘历史拆股调整股价**来替代日度真实市值；必须完成文件发行日、股份类别、增发回购、股本拆分、当时未调整价格和历史证券身份的核验。参考：https://www.sec.gov/search-filings/edgar-application-programming-interfaces
3. 需要扩展到退市和历史上市证券时，首选同时提供删除/更名/公司行动历史的可审计股票数据库（如 Nasdaq Data Link Sharadar SEP、SF1）。本项目冻结于 2026-10-12 的资产池存在幸存者偏差，历史市值无法消除此缺陷。

## 不可妥协的格式

文件：`us_daily_pipeline/market_cap_pit_evidence/YYYY-MM-DD.json`

```json
{
  "schema_version": "pit_daily_market_cap_evidence_v1",
  "market_session": "2026-10-12",
  "cohort_sha256": "从通过验收的研究报告中复制原始SHA256",
  "source": {
    "dataset_id": "真实供应商及数据集标识",
    "source_type": "VENDOR_AS_PUBLISHED_DAILY_MARKET_CAP",
    "historical_point_in_time_vintages_attested": true,
    "corporate_actions_data_licensed_and_verified": true,
    "security_identity_mapping_verified": true
  },
  "records": [
    {
      "asset_id": "来自 Alpaca 冻结池的真正对应证券唯一ID",
      "symbol": "与历史研究事件对应的股票代码",
      "signal_date": "2026-10-05",
      "asof_market_date": "2026-10-05",
      "security_type": "COMMON_STOCK",
      "market_cap_usd": 1500000000,
      "known_at_utc": "2026-10-05T21:00:00+00:00",
      "vendor_vintage_id": "原供应商此日期实际发布的记录版本ID",
      "identity_history_verified": true,
      "corporate_actions_verified": true
    }
  ]
}
```

以上仅说明模式，**不是有可信来源的真实证券记录，严禁当成生产证据**。普通股以外使用 `security_type=NON_COMMON` 且 `market_cap_usd=null`。

## 验证逻辑

- 对 12 周已成熟的五日持有事件，按 **asset_id + 历史信号日** 精确匹配发行时点市值。
- 证券类型、公司行动、上市身份必须具有审计依据。
- `known_at_utc` 必须严格**早于该信号假设入场日的美东 09:30**，否则是前视，不允许进入统计。
- 所有历史信号日必须对应日度市值 `asof_market_date`，不允许用 2026-10-12 快照回填。
- 要求事件层覆盖率≥99%，否则整个 B/C 历史绩效标记 `BLOCKED_HISTORICAL_PIT_CAP_EVENT_COVERAGE`，不从已知样本择优。
- 基础事件已具备股价≥5美元、ADV20≥1000万美元条件；只有市值和证券类型数据核实后，才可比较 B≥10亿美元和 C≥20亿美元的条件历史成绩。
- 即便完成，也只是 **2026-10-12 固定幸存者资产池的条件回测**，不能自称无幸存者偏差或独立样本外 Alpha。

运行：
```bash
python us_daily_pipeline/pit_market_cap_research_v1.py
```

缺失证据的正确输出是 `BLOCKED_NO_HISTORICAL_PIT_CAP_SOURCE`，而不是 0 条收益或 0% 中签/胜率。

**禁止**从本档案修改冻结原文十大策略条件、正式市值准入10亿美元、价格5美元、成交额1000万美元或启用自动交易。
