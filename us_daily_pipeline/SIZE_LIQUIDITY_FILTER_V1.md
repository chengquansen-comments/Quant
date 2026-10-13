# 美股十大策略｜普通股市值与流动性准入 v1.0

## 本次启用的研究过滤层（不改原文十大策略）

- A组：原始历史研究候选，不删除、不篡改历史。
- B组（默认正式**研究观察**名单）：普通股；信号日可知总市值≥**1,000,000,000 USD**；最近20根已收盘日K的收盘价×成交量平均≥**10,000,000 USD/日**；当日收盘价≥**5 USD**。
- C组（稳健性对照）：B组相同条件，但总市值≥**2,000,000,000 USD**。
- <300,000,000 USD直接拦截；300,000,000–1,000,000,000 USD同样不进入B名单。
- 普通股以外的 ETF、ETN、权证、SPAC单位、基金，以及类型未确认的资产，**不判定为B或C达标**。保留在A原始研究中。
- 不存在市值、证券类型的可靠事实时，一律 `MISSING_PIT_MARKET_CAP` / `UNVERIFIED_OR_NONCOMMON_SECURITY`，**不放行且不称为市值不达标、无信号或零收益**。

## 数据来源和准入约束

冻结的 Alpaca `/v2/assets` 只有当前资产目录，**没有可靠的总市值和证券精细类型**，因此不能根据它虚构市值。新增的 `size_liquidity_filter.py` 支持按交易日导入事先取得并核对的证券类型与市值证据，路径：

`us_daily_pipeline/size_filter_evidence/YYYY-MM-DD.json`

证据示例（仅演示结构，**不是实际股票数据，不可直接作为生产证据**）：

```json
{
  "market_session": "YYYY-MM-DD",
  "cohort_sha256": "<经核验的冻结证券池SHA256>",
  "security_types": {
    "EXAMPLE": {"security_type": "COMMON_STOCK"}
  },
  "market_caps": {
    "EXAMPLE": {
      "market_cap_usd": 1500000000,
      "asof_date": "YYYY-MM-DD",
      "observed_at_utc": "YYYY-MM-DDT20:30:00+00:00",
      "source": "有审计记录的具体数据供应商或官方披露"
    }
  }
}
```

日期必须和当日筛选一致；`asof_date` 不得晚于信号日、距信号日不得超过7个自然日；`observed_at_utc` 不得晚于信号日；缺失或错误则关闭准入。每一项真实供应商证券类型映射和市值计算口径，都需要补充来源审计；不允许将今天的市值用于过去的历史信号。暂未接通市值历史时点源之前，**B/C实际通过数量可能为0，这只是未核验，不是没有符合条件的股票**。

## 交付与验证

新增 `size_filter_audit.json`、`size_filter_b_candidates.json`、`size_filter_c_candidates.json`、`size_filter_report.md`；其结果随每日策略报告、不可变研究归档、研究播报记录同步。上一版本的1,447条原始候选仍在A组保留。

A/B/C一周历史回测需要信号日当时**真实可知的市值**及当期证券类型，未满足前必须打印 `BLOCKED_PIT_CAP_HISTORY_NOT_VERIFIED`，不能把未经筛选的一周成绩冒充筛选后的成绩。先前的固定5日历史事件研究持续保持研究口径，不变成正式交易或前瞻Alpha。

代码 `us_daily_pipeline/size_liquidity_filter.py`；覆盖测试 `us_daily_pipeline/test_size_liquidity_filter.py`。不修改冻结策略引擎或88项参数，自动下单继续禁用。
