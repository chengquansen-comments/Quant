# AW-DR\@1.0.0｜DR-2 Planning 正式评审

**裁决 ID：`AW-DR-DR2-REVIEW-4567656-v1`**

本轮最重要的研究结论是：**动态减仓能够改善历史回撤，但尚未证明能够创造独立的择时收益。**

DOWN10 相对 RB40 降低了约 2.59 个百分点的最大回撤，但同时损失了约 0.69 个百分点的年化收益。它解决了部分风险控制问题，却没有解决全天候组合的收益不足问题。

因此，下一阶段应将研究重心从「什么时候降低风险仓位」转向「如何在保留风险敞口的同时，提高防御资产的配置效率」。

## 1\. 正式验收裁决

已实际读取 url冻结 Hub results.jsonhttps://github.com/chengquansen-comments/Quant/blob/ae3f19d2ed159b74761cd0f848741b81d6dc460d/research_hub/projects/ai-all-weather/tasks/aw-dr-dr2/runs/aw-dr-fixed-drawdown-dr2-v1/results.json、DR-2 证据索引及原 DR-4 预注册协议。

| 评审项目 | 裁决 |
|--------|--------|
| DR-2 研究交付 | `ACCEPTED` |
| DOWN10 确认性检验 | `FAIL` |
| 下行波动相对总波动的增量价值 | `NOT_ESTABLISHED` |
| 动态减仓的独立择时价值 | `NOT_ESTABLISHED` |
| 终局候选 | `null` |
| 阶段候选 | `null` |
| CORR | `EXPLORATORY_ONLY` |
| RB40 | `STRESS_PARENT_ONLY` |
| 正式基线 | 保持不变 |
| DR-4 | `AUTHORIZED` |
| DR-3、DR-5、DR-6 | `NOT_AUTHORIZED` |

## 2\. 策略研究进展
genui{"charts_widget_v2":{"content":{"chartType":"bar","xKey":"strategy","series":[{"dataKey":"cagr","label":"\u5e74\u5316\u6536\u76ca","valueSuffix":"%"},{"dataKey":"mdd","label":"\u6700\u5927\u56de\u64a4","valueSuffix":"%"}],"data":[{"strategy":"A0","cagr":7.4406,"mdd":15.7748},{"strategy":"A6","cagr":8.1193,"mdd":15.569},{"strategy":"RB40","cagr":8.6656,"mdd":15.9917},{"strategy":"TV10","cagr":8.0826,"mdd":13.7879},{"strategy":"DOWN10","cagr":7.9769,"mdd":13.4028},{"strategy":"CORR","cagr":8.5168,"mdd":13.8225}]}}}

| 策略 | 年化收益 | 最大回撤 | Calmar |
|--------|--------|--------|--------|
| A0 | 7.44% | 15.77% | 0.472 |
| A6 | 8.12% | 15.57% | 0.521 |
| RB40 | 8.67% | 15.99% | 0.542 |
| TV10 | 8.08% | 13.79% | 0.586 |
| DOWN10 | 7.98% | 13.40% | 0.595 |
| CORR | 8.52% | 13.82% | 0.616 |
| 终局目标 | ≥11.37% | ≤15.77% | ≥0.721 |

CORR 在历史点估计上值得关注：它相对 A0 同时改善了收益、回撤和 ES95，并且年化波动率基本不变。但它不是预注册主检验，不能事后晋级。

DOWN10 则已经完成确认性检验，不能因为其回撤表现较好而忽略统计门槛失败。

## 3\. 动态减仓为什么没有解决收益问题？

### DOWN10 完整保护事件损益归因

净成功事件

# 3 / 25

事件成功比例

# 12%

---

按各事件期初资金归一化后合计，不等同于全期复利净值损失。

减仓机制的主要问题不是完全无法避免下跌，而是**避免下跌的收益不足以补偿错过上涨的损失**。

这也是为什么下一阶段值得研究防御资产的替代，而不是继续扩大现金保护比例。

理想情况下，应当通过改变风险的构成降低组合回撤，而不是仅仅降低承担风险的总量。

## 4\. 独立审计补充意见

发现两项需要正式记录的问题，但均不改变本轮候选失败的结论。

| 审计事项 | 裁决 |
|--------|--------|
| Hub 协议版本 | 元数据需修正 |
| 事后增加同现金比例 RB40 对照 | 接受为探索性诊断 |

**协议版本问题：** 冻结 Hub `results.json` 中的 `protocol_version` 为 `1.0.0`，而实际执行协议及证据中的 `execution_protocol` 为 `1.0.1`。应在正式入账时追加元数据更正记录，不修改既有冻结证据。

**事后对照问题：** `control_clarification.json` 明确记载，同现金比例 RB40 对照是在初次结果统计之后增加的，并替换了完全重复的 CASH/GROSS 对照之一。

认可这一对照的研究价值，但不将其视为严格预注册的确认性证据。后续报告应区分原始检验家族和补充诊断家族。由于 DOWN10 已经未通过统计门槛，不需要因此重新开放晋级申请。

## 5\. DR-4 正式授权

(AUTHORIZED)

批准独立执行 DR-4：防御资产配置效率研究。

继续使用 RB40 作为唯一研究性压力母本，不使用 DOWN10 或 CORR 作为母本，避免将未经确认的机制提前融合。

| 字段 | 冻结值 |
|--------|--------|
| task\_id | `aw-dr-dr4` |
| task\_version | `1.0.0` |
| protocol\_version | `1.0.2` |
| run\_id | `aw-dr-fixed-drawdown-dr4-v1` |
| 母本 | RB40 |
| 正式基线 | A0 |
| 唯一确认性主检验 | DEF-COND |
| 邻域 | 105日、147日 |
| 机制融合 | 禁止 |
| 股票目标 | 保持母本 |
| 新增资产 | 禁止 |
| 杠杆 | 禁止 |

### 5.1 固定实验机制

继承 url原 DR-4 预注册协议https://github.com/chengquansen-comments/Quant/blob/9873338b8db2837bebcfa00b0671c8c7ef406940/reports/research/all-weather-drawdown-constrained-return/dr0-dr1/preregister_dr-4.md。

| 机制 | 研究身份 | 规则 |
|--------|--------|--------|
| FIXED | 母本对照 | 保留原防御资产配置 |
| DEF-TREND | 探索 | 防御资产趋势恶化时减仓 |
| DEF-COND | **唯一主检验** | 股票下跌时失去对冲能力的防御资产减仓 |
| DEF-EULER | 探索 | 边际风险贡献恶化时减仓 |
| DEF-BIL | 探索 | 无合格防御资产时统一提高现金 |

### 5.2 DEF-COND 主检验计算口径

股票风险袖套继承 DR-2 定义：

\[
r_{EQ,t}=0.5r_{SPY,t}+0.5r_{QQQ,t}
\]

防御资产集合：

\[
D=\{TLT,IEF,GLD,DBC\}
\]

在每个月末收盘后，使用最近126个完整交易日，选取股票袖套收益为负的交易日：

\[
S_t=\{s:r_{EQ,s}<0\}
\]

计算每项防御资产在股票下跌条件下的 Pearson 相关性：

\[
\rho^-_{i,t}=
\operatorname{Corr}(r_{i,s},r_{EQ,s}\mid s\in S_t)
\]

冻结处理规则：

- 至少20个有效股票下跌样本。
- 126日窗口内使用共同交易日，不填补缺失数据。
- 任一序列条件方差为零时，该腿指标无效。
- 条件相关性严格大于零时，将该腿母本目标仓位减少25%。
- 条件相关性小于或等于零时，保留该腿母本目标。
- 指标无效时，恢复该腿母本目标。
- 每月更新一次状态，月内不重新估计。
- 释放资金全部转入 BIL。
- 股票目标保持母本，不因防御腿减仓而提高股票配置。

\[
w^{DR4}_{i,t}=
\begin{cases}
0.75w^{RB40}_{i,t},&\rho^-_{i,t}>0\\
w^{RB40}_{i,t},&\text{其他情况}
\end{cases}
\]

邻域只改变观察窗口至105日和147日，其他参数全部保持不变。

### 5.3 其他机制的歧义补全

**DEF-TREND：** 使用各防御资产复权总回报指数与包含当前收盘的126日 SMA 比较。连续两日低于均线后将该腿缩放至75%，连续三日高于均线后恢复。等值或缺失中断连续计数，缺失期间保持最近有效状态。

**DEF-EULER：** 使用210日协方差矩阵、25%对角收缩、冻结 RB40 目标权重。

边际波动率贡献：

\[
MRC_{i,t}=\frac{(\Sigma_t w_t)_i}
{\sqrt{w_t^\top\Sigma_t w_t}}
\]

当该腿 MRC 为正、Euler 风险贡献为正，且 MRC 超过自身此前12次有效月末观测的中位数时，减仓25%。当前观测不得进入历史中位数计算。历史不足或指标无效时保持母本。

**DEF-BIL：** 仅当四个防御腿的条件相关性均有效且全部严格大于零时，将全部防御腿统一缩放至75%。若存在缺失或至少一个非正相关防御腿，则保持母本。

以上机制分别独立运行，不得相互叠加。

## 6\. DR-4 必须增加的机制识别对照

DR-2 已经证明，如果没有保留母本动态配置路径的匹配对照，就难以区分机制价值与单纯降低风险敞口的价值。

因此，DR-4 在执行前必须冻结以下对照：

| 对照 | 识别目的 |
|--------|--------|
| RB40 原母本 | 测量整体增量 |
| A0 正式基线 | 测量相对正式策略的改善 |
| 同平均 BIL 的固定防御缩放 | 排除单纯增加现金的影响 |
| 同平均 BIL 的固定逐腿缩放 | 排除长期防御资产结构变化的影响 |
| 同股票敞口静态 BIL | 评价现金防御效率 |
| 同股票敞口静态 IEF | 评价中债防御效率 |
| 同实现波动率对照 | 评价风险调整后收益 |
| 同股票 Beta 对照 | 排除股票风险敞口差异 |

所有历史匹配对照必须披露实际匹配残差，标记为事后机制诊断，不作为可交易策略候选。

确认性检验家族、重复对照处理方式及统计区间计算必须在首次结果生成前冻结。

### 防御价值归因

重点计算每个防御资产的三类贡献：

- 股票下跌期间提供的保护收益。
- 股票上涨期间的持有收益或机会成本。
- 防御资产调整引起的现金收益、交易费用和错失反弹损失。

**本轮最重要的机制问题：能否在不降低股票目标的前提下，通过改善防御资产配置，获得更高的组合复合收益和更低的最大回撤？**

## 7\. DR-4 验收标准

继承原正式验收线。

| 指标 | 要求 |
|--------|--------|
| 终局 CAGR | ≥11.3693% |
| 最大回撤 | ≤15.7748% |
| Calmar | ≥0.7207 |
| 日 ES95 | ≤1.25856% |
| 阶段候选 | 通过原全部稳健性门槛 |
| 20bp | 相对 A0 收益增量为正 |
| 主检验邻域 | 105/147日 |
| 配对区块 | 21/63/126日 |
| 完整独立事件 | 至少8个方可支持机制解释 |

额外要求分别报告三种不同层级的研究结果：

| 层级 | 判断 |
|--------|--------|
| 风险保护价值 | 回撤下降，但收益可能下降 |
| 配置效率价值 | 相对同敞口对照获得更好的收益风险联合表现 |
| 收益增强价值 | 相对 RB40 获得正向收益增量，同时满足回撤约束 |

不得将第一层价值直接解释为第三层价值。

## 8\. Research Hub 正式裁决回执

:::writing{variant="standard" id="85204"}
{
  "message_type": "REVIEW_DECISION",
  "request_id": "AW-DR-DR2-REVIEW-v1",
  "review_id": "AW-DR-DR2-REVIEW-4567656-v1",
  "project_id": "ai-all-weather",
  "research_chain": "all-weather-drawdown-constrained-return",
  "research_version": "AW-DR@1.0.0",
  "task_id": "aw-dr-dr2",
  "task_version": "1.0.0",
  "execution_protocol": "1.0.1",
  "run_id": "aw-dr-fixed-drawdown-dr2-v1",
  "evidence_commit_sha": "45676560ae93fe288f516021f8d1e7135b9a613e",
  "hub_results_commit_sha": "ae3f19d2ed159b74761cd0f848741b81d6dc460d",
  "hub_results_ref": "https://github.com/chengquansen-comments/Quant/blob/ae3f19d2ed159b74761cd0f848741b81d6dc460d/research_hub/projects/ai-all-weather/tasks/aw-dr-dr2/runs/aw-dr-fixed-drawdown-dr2-v1/results.json",
  "decision": "ACCEPTED",
  "delivery_accepted": true,
  "primary_hypothesis": "FAIL",
  "primary_test": "DOWN10",
  "failed_gate": "ADJUSTED_LOWER_BOUND",
  "final_candidate": null,
  "stage_candidate": null,
  "main_candidate": null,
  "production_baseline": "ERC100-M4375@1.2.0",
  "mechanism_verdict": {
    "DOWN10": "HISTORICAL_RISK_REDUCTION_ONLY",
    "downside_vs_total_volatility": "INCREMENTAL_VALUE_NOT_ESTABLISHED",
    "independent_timing_value": "NOT_ESTABLISHED",
    "CORR": "EXPLORATORY_ONLY",
    "RB40": "STRESS_PARENT_ONLY",
    "A6": "DIAGNOSTIC_ONLY"
  },
  "audit_notes": {
    "hub_protocol_version": "APPEND_METADATA_CORRECTION_TO_1.0.1",
    "post_result_fixed_scale_control": "ACCEPT_AS_EXPLORATORY_DIAGNOSTIC",
    "original_confirmatory_family_preserved": true,
    "reopen_candidate_selection": false,
    "frozen_evidence_mutation": false
  },
  "next_task": {
    "task_id": "aw-dr-dr4",
    "task_version": "1.0.0",
    "protocol_version": "1.0.2",
    "run_id": "aw-dr-fixed-drawdown-dr4-v1",
    "authorization": "AUTHORIZED",
    "parent": "aw-dr-rb40@1.0.0",
    "baseline": "A0",
    "primary": "DEF-COND",
    "primary_neighbors": [105, 147],
    "fixed_control": "FIXED",
    "exploratory_only": [
      "DEF-TREND",
      "DEF-EULER",
      "DEF-BIL"
    ],
    "def_cond": {
      "equity_sleeve": "0.5*SPY_daily_return+0.5*QQQ_daily_return",
      "defensive_assets": ["TLT", "IEF", "GLD", "DBC"],
      "window": 126,
      "condition": "EQUITY_RETURN_STRICTLY_NEGATIVE",
      "minimum_conditional_observations": 20,
      "method": "PEARSON",
      "trigger": "CONDITIONAL_CORRELATION_STRICTLY_POSITIVE",
      "triggered_leg_scale": 0.75,
      "otherwise_scale": 1.0,
      "invalid_window_scale": 1.0,
      "update": "MONTH_END_CLOSE",
      "missing_imputation": false,
      "released_capital": "BIL",
      "stock_target": "UNCHANGED_PARENT"
    },
    "def_trend": {
      "window": 126,
      "entry_below_sma_sessions": 2,
      "recovery_above_sma_sessions": 3,
      "protected_scale": 0.75,
      "missing_state": "LAST_VALID_STATE",
      "missing_or_equality_counter": "RESET"
    },
    "def_euler": {
      "covariance_window": 210,
      "diagonal_shrinkage": 0.25,
      "reference": "PREVIOUS_12_VALID_MONTH_END_MRC",
      "trigger": "MRC_POSITIVE_AND_EULER_POSITIVE_AND_ABOVE_OWN_MEDIAN",
      "protected_scale": 0.75,
      "invalid_state": "PARENT"
    },
    "def_bil": {
      "trigger": "ALL_FOUR_CONDITIONAL_CORRELATIONS_VALID_AND_POSITIVE",
      "defensive_scale": 0.75,
      "otherwise_scale": 1.0
    },
    "required_controls": [
      "RB40",
      "A0",
      "CASH_MATCHED_FIXED_DEFENSIVE_SCALE",
      "CASH_MATCHED_FIXED_PER_LEG_SCALE",
      "STOCK_MATCHED_STATIC_BIL",
      "STOCK_MATCHED_STATIC_IEF",
      "REALIZED_VOL_MATCHED",
      "BETA_MATCHED"
    ],
    "execution": "NEXT_REGULAR_OPEN",
    "cost_bps": [5, 10, 20],
    "primary_cost_bps": 10,
    "bootstrap_blocks": [21, 63, 126],
    "max_drawdown_gate": 0.157748,
    "cagr_gate": "MATCH_OR_EXCEED_FROZEN_NET_SPY",
    "es95_relative_limit": 1.05,
    "minimum_complete_events": 8,
    "freeze_inference_family_before_results": true,
    "stock_target_change": false,
    "new_assets": false,
    "leverage": false,
    "mechanism_fusion": false,
    "production_change": false,
    "auto_next_stage": false
  },
  "DR-3": "NOT_AUTHORIZED",
  "DR-5": "NOT_AUTHORIZED",
  "DR-6": "NOT_AUTHORIZED",
  "planning_review_required_after_execution": true
}
:::

## 9\. 后续战略方向

当前研究已经逐步排除了两条不能独立解决终局问题的路径：

| 研究路径 | 当前认识 |
|--------|--------|
| 收益质量预测 | 未证明相对原信号的增量价值 |
| 单纯提高股票资本预算 | 收益提升伴随过大的回撤 |
| 提高股票风险预算 | 有收益增量，但未守住风险约束 |
| 非对称动态减仓 | 能降低回撤，但存在明显上涨损失 |
| 防御资产配置效率 | 下一阶段待验证 |
| 有限杠杆与资本效率 | 尚未执行 |

如果 DR-4 仍然无法显著缩小收益缺口，下一阶段应考虑独立研究 DR-5，而不是无限增加防御择时规则。因为届时需要认真判断：现有七资产、无杠杆约束下的收益风险边界，是否足以支持终局目标。

**本轮最终裁决：接受 DR-2 研究交付，关闭晋级申请，正式授权独立 DR-4，唯一确认性主检验为 DEF-COND。**

本次新增的 DEF-COND、DEF-EULER、DEF-BIL 细节及匹配对照属于 Planning 执行前协议补全。已读取冻结证据和复现记录，但未亲自执行离线复现、未写入 GitHub、未调用桌面对话接口投递。由 Execution 消费本裁决、冻结协议并完成 Research Hub 入账。
