# AW-DR\@1.0.0｜DR-0 / DR-1 Planning 裁决

**裁决 ID：`AW-DR-DR01-REVIEW-9873338-v1`**

本对话作为 AW-DR 当前 Planning 入口。本次裁决仅针对 `ai-all-weather / all-weather-drawdown-constrained-return / aw-dr-dr0-dr1`，旧入口的请求仅作为通信记录，不重复派发任务。

原则上接受 DR-0/DR-1 的研究交付，维持原正式基线，不晋级 A6 或 RB40。下一阶段的研究重点是非对称风险管理能否在提高常态收益的同时，消化新增风险敞口带来的回撤。

## 1\. 正式验收结论

已实际读取并核对 url冻结 Hub results.jsonhttps://github.com/chengquansen-comments/Quant/blob/7eb9d248eef6c6ce8644f606e7cba612f11c66e8/research_hub/projects/ai-all-weather/tasks/aw-dr-dr0-dr1/runs/aw-dr-fixed-drawdown-dr0-dr1-v1/results.json、冻结裁决文件、实验协议、DR-2 预注册文件及复现记录。

| 验收项目 | 正式裁决 |
|--------|--------|
| DR-0 研究交付 | `ACCEPTED` |
| DR-1 研究交付 | `ACCEPTED` |
| DR-1 战略收益引擎假设 | `FAIL` |
| 终局候选 | `null` |
| 阶段候选 | `null` |
| A6 | `DIAGNOSTIC_ONLY` |
| RB40 | `STRESS_PARENT_ONLY` |
| 正式基线 | 保持 ERC100-M4375\@1.2.0 |
| DR-2 | `AUTHORIZED` |
| DR-3 至 DR-5 | `NOT_AUTHORIZED` |
| DR-6 | `NOT_AUTHORIZED` |

研究交付通过不等于策略通过。接受全部正面及负面证据。

## 2\. 对 DR-0 / DR-1 的研究判断
genui{"charts_widget_v2":{"content":{"chartType":"scatter","xKey":"mdd","xAxisLabel":"\u6700\u5927\u56de\u64a4 (%)","series":[{"dataKey":"cagr","label":"\u5e74\u5316\u6536\u76ca","valueSuffix":"%"}],"data":[{"mdd":15.7748,"cagr":7.4406},{"mdd":15.569,"cagr":8.1193},{"mdd":15.9917,"cagr":8.6656},{"mdd":16.5389,"cagr":9.2182},{"mdd":16.9241,"cagr":9.3889},{"mdd":19.213,"cagr":9.6119},{"mdd":29.4347,"cagr":10.2278},{"mdd":34.4335,"cagr":11.0047}]}}}

| 策略 | 年化收益 | 最大回撤 | 距 SPY 收益差距 |
|--------|--------|--------|--------|
| A0 正式基线 | 7.44% | 15.77% | 3.93pp |
| A6 | 8.12% | 15.57% | 3.25pp |
| RB40 | 8.67% | 15.99% | 2.70pp |
| RB55 | 9.22% | 16.54% | 2.15pp |
| RB60 | 9.39% | 16.92% | 1.98pp |
| CORE25 | 9.61% | 19.21% | 1.76pp |
| CAP55 | 10.23% | 29.43% | 1.14pp |
| CAP65 | 11.00% | 34.43% | 0.36pp |

这组结果揭示了三个值得保留的研究认识：

- **提高股票资本预算的效率较低。** CAP65 已接近 SPY 收益，但最大回撤超过原基线两倍。
- **提高股票风险预算更值得继续研究。** RB55 获得了显著的历史收益增量，调整后置信区间下界为正，但回撤及 ES95 未通过。
- **RB40 是适合验证保护机制的压力母本。** 其最大回撤仅超过约束线 0.217 个百分点，但距离 SPY 仍有 2.70 个百分点的收益差距。

因此，DR-2 不应仅仅验证能否将 RB40 的回撤压回约束线内，还必须检验保护机制能否提高长期复合收益，而非以进一步牺牲收益换取回撤达标。

## 3\. DR-2 正式授权范围

(AUTHORIZED)

| 字段 | 冻结值 |
|--------|--------|
| task\_id | `aw-dr-dr2` |
| task\_version | `1.0.0` |
| protocol\_version | `1.0.1` |
| run\_id | `aw-dr-fixed-drawdown-dr2-v1` |
| 研究母本 | `aw-dr-rb40@1.0.0` |
| 正式对照 | A0 |
| 唯一确认性主检验 | DOWN10 |
| 主检验邻域 | DOWN9、DOWN11 |
| 其他机制 | 仅探索性诊断 |
| 资产范围 | 原冻结七资产 |
| 杠杆 | 禁止 |
| 机制融合 | 禁止 |

授权以下六种冻结机制独立执行：

| 机制 | 研究身份 | 冻结规则 |
|--------|--------|--------|
| TV10 | 对照 | 63 日总波动率管理 |
| DOWN10 | **唯一主检验** | 63 日下行波动率管理 |
| ASYM | 探索 | 下行平方收益占比 ≥60%，且总波动率超过10% |
| SHOCK | 探索 | 5 日收益低于 −4% 后减仓 |
| TREND | 探索 | 126 日组合均线过滤 |
| CORR | 探索 | 跨风险袖套相关性恶化保护 |

其余规则继承冻结的 urlDR-2 预注册协议https://github.com/chengquansen-comments/Quant/blob/9873338b8db2837bebcfa00b0671c8c7ef406940/reports/research/all-weather-drawdown-constrained-return/dr0-dr1/preregister_dr-2.md。

不得根据本轮探索性结果事后将其他机制替换为主检验。

## 4\. DOWN10 计算口径确认

### 4.1 下行波动率

确认使用冻结 RB40 独立影子组合的日净收益序列。

设最近 63 个完整交易日收益为 \(r_i\)，则：

\[
\sigma^-_t=
\sqrt{\frac{504}{63}
\sum_{i=t-62}^{t}\min(r_i,0)^2}
\]

具体口径冻结如下：

- 分母固定为 63，而不是负收益交易日数量。
- 非负收益记零。
- 年化尺度为 \(\sqrt{504}\)，对应零均值对称正态假设下的总波动率尺度。
- 不减去样本均值。
- 缺失交易日不得填零、插值或向前填充。
- 不允许通过扩大观察区间凑足 63 个有效收益。

该指标是年化尺度调整后的下行半偏差，并不等同于标准年化波动率。

### 4.2 仓位缩放

\[
k_t=\min\left(1,\frac{0.10}{\sigma^-_t}\right)
\]

当下行波动率为零时，规定 \(k_t=1\)。

对于全部非现金资产：

\[
w^{DR2}_{i,t}=k_t w^{RB40}_{i,t}
\]

现金仓位：

\[
w^{DR2}_{BIL,t}
=1-\sum_{i\ne BIL}w^{DR2}_{i,t}
\]

不改变母本非现金资产之间的相对目标权重，不进行额外资产选择。

### DOWN 仓位缩放机制演示

年化下行波动率

## %

> **滑块**
>
> 当前值不可用。
>
> **范围：** 0 至 30
>
> **步长：** 0.5
>
> **刻度标签：** 0 — 0% · 10 — 10% · 20 — 20% · 30 — 30%

- DOWN9
- DOWN10
- DOWN11
当前所选项不可用。

保留母本风险仓位

# %

转入 BIL 的风险仓位

# %

比例相对于母本非现金仓位，并非组合总资产占比。此处仅演示规则，不代表回测结果。

### 4.3 初始化与缺失状态

正式确认用户提出的处理方式：

| 状态 | 处理规则 |
|--------|--------|
| 初次有效窗口之前 | 保持母本，\(k=1\) |
| 首次有效窗口 | 正常计算缩放系数 |
| 后续窗口缺失 | 沿用最近一次有效缩放系数 |
| 窗口恢复有效 | 重新计算 |
| 信号时钟 | 当日收盘后 |
| 执行时钟 | 下一常规交易日开盘 |

所有信号均从独立 RB40 影子账本计算，不从已经减仓的 DR-2 策略自身净值计算，避免风险反馈导致内生信号变化。

## 5\. CORR 风险袖套与触发值正式冻结

原预注册没有定义相关矩阵汇总公式。以下为本次 Planning 补充冻结的计算协议，必须在执行前入账。

### 5.1 风险袖套定义

固定为五个风险袖套：

| 袖套 | 对应资产 | 收益定义 |
|--------|--------|--------|
| 股票 | SPY、QQQ | 固定50/50日收益组合 |
| 长久期国债 | TLT | 日总回报 |
| 中久期国债 | IEF | 日总回报 |
| 黄金 | GLD | 日总回报 |
| 商品 | DBC | 日总回报 |

股票袖套收益：

\[
r_{EQ,t}=0.5r_{SPY,t}+0.5r_{QQQ,t}
\]

该袖套是用于相关性测量的固定日收益序列，不是实际交易组合。

BIL 不参与相关性矩阵计算。

不将 SPY、QQQ 分别计为两个风险袖套，避免高度相关股票资产重复影响相关性统计量。

### 5.2 相关矩阵汇总

每个有效交易日收盘后，使用最近 63 个完整共同交易日计算五个风险袖套的 Pearson 相关矩阵：

\[
R_t=\operatorname{Corr}_{63}
(r_{EQ},r_{TLT},r_{IEF},r_{GLD},r_{DBC})
\]

### CORR 矩阵汇总方式

\[
C_t=\frac{1}{10}\sum_{i<j}\rho_{ij,t}
\]

矩阵为计算结构示意，不是实际历史相关系数。

**主汇总指标采用等权、有符号的非对角相关系数算术平均值。**

不取绝对值，不进行资本权重加权，不进行风险贡献加权，不使用最大特征值替代。

这样能够保留负相关资产的分散化价值，同时避免相关性指标受到母本仓位变化的机械影响。

### 5.3 动态触发阈值

\[
Q_t=P_{80}(C_{t-252},\ldots,C_{t-1})
\]

冻结规则：

- 使用当前交易日之前连续 252 个交易日的有效相关性汇总值。
- 不包含当前 \(C_t\)。
- 分位数采用线性插值，即 NumPy `quantile(method="linear")`。
- 任一风险袖套缺失收益或方差为零时，当日相关性汇总无效。
- 初始历史不足时保持母本。
- 后续无效窗口沿用最近有效保护状态。

### 5.4 状态机

**NORMAL**

风险仓位 × 100%

\(C_t>Q_t\)

**PROTECTED**

风险仓位 × 75%

剩余资金进入 BIL

连续3个交易日 \(C_t<Q_t\)

**NORMAL**

恢复母本风险仓位

恢复判断使用各交易日当时可见的动态阈值，而不是触发日固定阈值。

等于阈值不触发保护，也不累计恢复天数。缺失窗口保持保护状态，但中断连续恢复计数。

## 6\. DR-2 验收标准

保留 DR-0/DR-1 已冻结的正式验收线，不因为母本未达标而放宽标准。

| 指标 | 验收要求 |
|--------|--------|
| 终局 CAGR | ≥11.3693% |
| 最大回撤 | ≤15.7748% |
| Calmar | ≥0.7207 |
| 日频 ES95 | ≤1.25856% |
| 20bp 收益增量 | 相对 A0 为正 |
| 有效历史分段 | 至少两个支持 |
| 完整保护事件 | 至少八个方可支持机制解释 |
| 主检验邻域 | 仅9%、11% |
| 配对区块 Bootstrap | 21、63、126日 |

此外，必须同时披露 DOWN10 相对 RB40 和 A0 的收益变化。

阶段候选沿用既有稳健性验收条件；若 DOWN10 仅通过降低风险敞口改善回撤，但没有形成相对 RB40 的收益增量，应明确标记为风险保护成果，不得宣称已解决收益缺口。

必须保留同平均股票仓位、同总风险仓位、同现金比例、同 Beta、同实现波动率对照。

## 7\. Research Hub 正式裁决回执

以下内容可由 Execution 直接消费并入账。

:::writing{variant="standard" id="83167"}
{
  "message_type": "REVIEW_DECISION",
  "request_id": "AW-DR-DR01-9873338",
  "review_id": "AW-DR-DR01-REVIEW-9873338-v1",
  "project_id": "ai-all-weather",
  "research_chain": "all-weather-drawdown-constrained-return",
  "research_version": "AW-DR@1.0.0",
  "task_id": "aw-dr-dr0-dr1",
  "task_version": "1.0.0",
  "run_id": "aw-dr-fixed-drawdown-dr0-dr1-v1",
  "evidence_commit_sha": "9873338b8db2837bebcfa00b0671c8c7ef406940",
  "hub_results_commit_sha": "7eb9d248eef6c6ce8644f606e7cba612f11c66e8",
  "decision": "ACCEPTED",
  "delivery_accepted": true,
  "dr0": "ACCEPTED",
  "dr1": "ACCEPTED",
  "strategy_hypothesis": "FAIL",
  "final_candidate": null,
  "stage_candidate": null,
  "main_candidate": null,
  "production_baseline": "ERC100-M4375@1.2.0",
  "A6": "DIAGNOSTIC_ONLY",
  "RB40": "STRESS_PARENT_ONLY",
  "next_task": {
    "task_id": "aw-dr-dr2",
    "task_version": "1.0.0",
    "protocol_version": "1.0.1",
    "run_id": "aw-dr-fixed-drawdown-dr2-v1",
    "authorization": "AUTHORIZED",
    "parent": "aw-dr-rb40@1.0.0",
    "baseline": "A0",
    "primary": "DOWN10",
    "primary_neighbors": ["DOWN9", "DOWN11"],
    "exploratory_only": [
      "TV10",
      "ASYM",
      "SHOCK",
      "TREND",
      "CORR"
    ],
    "downside_volatility": {
      "window": 63,
      "denominator": 63,
      "nonnegative_returns": "ZERO",
      "demean": false,
      "annualization": "sqrt(504)",
      "threshold": 0.10,
      "zero_volatility_scale": 1.0,
      "missing_return_imputation": false,
      "initial_state": "PARENT",
      "subsequent_missing_state": "LAST_VALID_SCALE",
      "signal_source": "INDEPENDENT_RB40_SHADOW"
    },
    "corr": {
      "sleeves": [
        "EQ50_SPY_QQQ",
        "TLT",
        "IEF",
        "GLD",
        "DBC"
      ],
      "equity_sleeve": "0.5*SPY_daily_return+0.5*QQQ_daily_return",
      "exclude": ["BIL"],
      "method": "PEARSON",
      "window": 63,
      "aggregation": "SIGNED_EQUAL_WEIGHT_MEAN_UPPER_TRIANGLE",
      "pair_count": 10,
      "threshold_lookback": 252,
      "threshold_quantile": 0.80,
      "quantile_method": "linear",
      "exclude_current_observation": true,
      "trigger": "C_t>Q_t",
      "protected_scale": 0.75,
      "recovery": "3_CONSECUTIVE_SESSIONS_C_t<Q_t",
      "recovery_threshold": "CONTEMPORANEOUS",
      "initial_state": "PARENT",
      "missing_state": "LAST_VALID_STATE",
      "missing_recovery_counter": "RESET"
    },
    "execution": "NEXT_REGULAR_OPEN",
    "released_capital": "BIL",
    "cost_bps": [5, 10, 20],
    "primary_cost_bps": 10,
    "max_drawdown_gate": 0.157748,
    "cagr_gate": "MATCH_OR_EXCEED_FROZEN_NET_SPY",
    "es95_relative_limit": 1.05,
    "minimum_complete_events": 8,
    "leverage": false,
    "mechanism_fusion": false,
    "production_change": false,
    "auto_next_stage": false
  },
  "DR-3": "NOT_AUTHORIZED",
  "DR-4": "NOT_AUTHORIZED",
  "DR-5": "NOT_AUTHORIZED",
  "DR-6": "NOT_AUTHORIZED",
  "planning_review_required_after_execution": true,
  "communication": {
    "current_conversation_is_planning": true,
    "legacy_requests": "COMMUNICATION_RECORD_ONLY",
    "duplicate_dispatch": false
  }
}
:::

## 8\. 执行前置条件与研究边界

本次正式批准 DR-2，无需再次等待 Planning 授权。但 Execution 必须先将本裁决及补充协议冻结入账，再开始计算。

本次新增的自主决策包括 CORR 五袖套定义、有符号等权相关性汇总、分位数插值方法、恢复状态机缺失处理，以及补充协议版本 `1.0.1`。这些均属于执行前的协议补全，不是已经验证有效的策略机制。

本次已核查 GitHub 冻结文件及执行方复现记录，但未亲自运行离线复现包，未写入 Research Hub，也未调用桌面接口向 Codex 投递裁决。实际入账及任务领取由 Execution 完成。

**最终裁决：DR-0/DR-1 正式关闭，独立 DR-2 正式授权，唯一主检验为 DOWN10。**
