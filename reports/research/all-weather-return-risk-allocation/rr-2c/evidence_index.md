# AW-RR RR-2C 收益风险联合配置

已见历史共 19 条初筛路径和 6 条追加历史反事实。六条补充路径中满足回撤和尾损约束的最高净年化为 8.3795%（S95-J-MV），距 SPY 尚差 2.990 个百分点。 达到终局全部数值门槛的可交易路径为 0 条。

[中文 HTML 报告](index.html) · [Markdown 报告](report.md) · [离线复现包](reproduce-rr2c.zip) · [校验和](manifest.sha256.json)

## 研究记录

- [all_candidate_gates.csv](all_candidate_gates.csv)
- [anchor_checks.csv](anchor_checks.csv)
- [attribution.csv](attribution.csv)
- [comparison.csv](comparison.csv)
- [feasibility_monthly.csv](feasibility_monthly.csv)
- [feasibility_protocol.json](feasibility_protocol.json)
- [feasibility_routes.json](feasibility_routes.json)
- [feasibility_summary.csv](feasibility_summary.csv)
- [final_result.json](final_result.json)
- [fixed-scale/comparison.csv](fixed-scale/comparison.csv)
- [fixed-scale/findings.md](fixed-scale/findings.md)
- [fixed-scale/leaveouts.csv](fixed-scale/leaveouts.csv)
- [fixed-scale/paired_contrasts.csv](fixed-scale/paired_contrasts.csv)
- [fixed-scale/paired_uncertainty.csv](fixed-scale/paired_uncertainty.csv)
- [fixed-scale/protocol.json](fixed-scale/protocol.json)
- [fixed-scale/scale_audit.csv](fixed-scale/scale_audit.csv)
- [frontier.csv](frontier.csv)
- [independent_reproduction.json](independent_reproduction.json)
- [index.html](index.html)
- [joint_ablation.csv](joint_ablation.csv)
- [joint_forecasts.csv](joint_forecasts.csv)
- [joint_monthly_solution.csv](joint_monthly_solution.csv)
- [joint_routes.json](joint_routes.json)
- [largest_contribution_removal.csv](largest_contribution_removal.csv)
- [match_residuals.csv](match_residuals.csv)
- [mechanism_ablation_log.csv](mechanism_ablation_log.csv)
- [mechanism_findings.md](mechanism_findings.md)
- [mechanism_screen.csv](mechanism_screen.csv)
- [oracle_comparison.csv](oracle_comparison.csv)
- [oracle_methodology.md](oracle_methodology.md)
- [oracle_nav.csv.gz](oracle_nav.csv.gz)
- [oracle_static_grid.csv](oracle_static_grid.csv)
- [oracle_targets.csv](oracle_targets.csv)
- [paired_uncertainty.csv](paired_uncertainty.csv)
- [period_influence.csv](period_influence.csv)
- [prior_routes.json](prior_routes.json)
- [protocol.json](protocol.json)
- [report.md](report.md)
- [reproduce-rr2c.zip](reproduce-rr2c.zip)
- [selection_freeze.json](selection_freeze.json)
- [verdict.json](verdict.json)
- [walkforward_choices.csv](walkforward_choices.csv)

## paths 逐日结果、目标与成交

| 方案 | 逐日持仓与净值 | 目标权重 | 成交账本 |
|---|---|---|---|
| A0 | [净值与持仓](paths/A0.csv.gz) | [目标](paths/A0-targets.csv) | [成交](paths/A0-orders.csv.gz) |
| A6 | [净值与持仓](paths/A6.csv.gz) | [目标](paths/A6-targets.csv) | [成交](paths/A6-orders.csv.gz) |
| B | [净值与持仓](paths/B.csv.gz) | 沿用 DR-4 冻结记录 | 沿用 DR-4 冻结记录 |
| BAL50 | [净值与持仓](paths/BAL50.csv.gz) | [目标](paths/BAL50-targets.csv) | [成交](paths/BAL50-orders.csv.gz) |
| C-COND | [净值与持仓](paths/C-COND.csv.gz) | [目标](paths/C-COND-targets.csv) | [成交](paths/C-COND-orders.csv.gz) |
| C-DEF | [净值与持仓](paths/C-DEF.csv.gz) | [目标](paths/C-DEF-targets.csv) | [成交](paths/C-DEF-orders.csv.gz) |
| C-MRC | [净值与持仓](paths/C-MRC.csv.gz) | [目标](paths/C-MRC-targets.csv) | [成交](paths/C-MRC-orders.csv.gz) |
| C-PREM | [净值与持仓](paths/C-PREM.csv.gz) | [目标](paths/C-PREM-targets.csv) | [成交](paths/C-PREM-orders.csv.gz) |
| C-TREND | [净值与持仓](paths/C-TREND.csv.gz) | [目标](paths/C-TREND-targets.csv) | [成交](paths/C-TREND-orders.csv.gz) |
| EQ-C55 | [净值与持仓](paths/EQ-C55.csv.gz) | [目标](paths/EQ-C55-targets.csv) | [成交](paths/EQ-C55-orders.csv.gz) |
| F-BAND-CAP | [净值与持仓](paths/F-BAND-CAP.csv.gz) | [目标](paths/F-BAND-CAP-targets.csv) | [成交](paths/F-BAND-CAP-orders.csv.gz) |
| F-BAND-EQ | [净值与持仓](paths/F-BAND-EQ.csv.gz) | [目标](paths/F-BAND-EQ-targets.csv) | [成交](paths/F-BAND-EQ-orders.csv.gz) |
| F-BAND-RANGE | [净值与持仓](paths/F-BAND-RANGE.csv.gz) | [目标](paths/F-BAND-RANGE-targets.csv) | [成交](paths/F-BAND-RANGE-orders.csv.gz) |
| F-EXACT-CAP | [净值与持仓](paths/F-EXACT-CAP.csv.gz) | [目标](paths/F-EXACT-CAP-targets.csv) | [成交](paths/F-EXACT-CAP-orders.csv.gz) |
| F-EXACT-EQ | [净值与持仓](paths/F-EXACT-EQ.csv.gz) | [目标](paths/F-EXACT-EQ-targets.csv) | [成交](paths/F-EXACT-EQ-orders.csv.gz) |
| F-EXACT-RANGE | [净值与持仓](paths/F-EXACT-RANGE.csv.gz) | [目标](paths/F-EXACT-RANGE-targets.csv) | [成交](paths/F-EXACT-RANGE-orders.csv.gz) |
| F-PENALTY-CAP | [净值与持仓](paths/F-PENALTY-CAP.csv.gz) | [目标](paths/F-PENALTY-CAP-targets.csv) | [成交](paths/F-PENALTY-CAP-orders.csv.gz) |
| F-PENALTY-EQ | [净值与持仓](paths/F-PENALTY-EQ.csv.gz) | [目标](paths/F-PENALTY-EQ-targets.csv) | [成交](paths/F-PENALTY-EQ-orders.csv.gz) |
| F-PENALTY-RANGE | [净值与持仓](paths/F-PENALTY-RANGE.csv.gz) | [目标](paths/F-PENALTY-RANGE-targets.csv) | [成交](paths/F-PENALTY-RANGE-orders.csv.gz) |
| J-ANCHOR | [净值与持仓](paths/J-ANCHOR.csv.gz) | [目标](paths/J-ANCHOR-targets.csv) | [成交](paths/J-ANCHOR-orders.csv.gz) |
| J-BL | [净值与持仓](paths/J-BL.csv.gz) | [目标](paths/J-BL-targets.csv) | [成交](paths/J-BL-orders.csv.gz) |
| J-MV | [净值与持仓](paths/J-MV.csv.gz) | [目标](paths/J-MV-targets.csv) | [成交](paths/J-MV-orders.csv.gz) |
| J-MV2 | [净值与持仓](paths/J-MV2.csv.gz) | [目标](paths/J-MV2-targets.csv) | [成交](paths/J-MV2-orders.csv.gz) |
| J-MV4 | [净值与持仓](paths/J-MV4.csv.gz) | [目标](paths/J-MV4-targets.csv) | [成交](paths/J-MV4-orders.csv.gz) |
| J-RETURN | [净值与持仓](paths/J-RETURN.csv.gz) | [目标](paths/J-RETURN-targets.csv) | [成交](paths/J-RETURN-orders.csv.gz) |
| J-RISK | [净值与持仓](paths/J-RISK.csv.gz) | [目标](paths/J-RISK-targets.csv) | [成交](paths/J-RISK-orders.csv.gz) |
| J-SHARPE | [净值与持仓](paths/J-SHARPE.csv.gz) | [目标](paths/J-SHARPE-targets.csv) | [成交](paths/J-SHARPE-orders.csv.gz) |
| J-TAIL | [净值与持仓](paths/J-TAIL.csv.gz) | [目标](paths/J-TAIL-targets.csv) | [成交](paths/J-TAIL-orders.csv.gz) |
| J-TREND | [净值与持仓](paths/J-TREND.csv.gz) | [目标](paths/J-TREND-targets.csv) | [成交](paths/J-TREND-orders.csv.gz) |
| MATCH-BETA | [净值与持仓](paths/MATCH-BETA.csv.gz) | [目标](paths/MATCH-BETA-targets.csv) | [成交](paths/MATCH-BETA-orders.csv.gz) |
| MATCH-CASH | [净值与持仓](paths/MATCH-CASH.csv.gz) | [目标](paths/MATCH-CASH-targets.csv) | [成交](paths/MATCH-CASH-orders.csv.gz) |
| MATCH-EQUITY_RC | [净值与持仓](paths/MATCH-EQUITY_RC.csv.gz) | [目标](paths/MATCH-EQUITY_RC-targets.csv) | [成交](paths/MATCH-EQUITY_RC-orders.csv.gz) |
| MATCH-STOCK | [净值与持仓](paths/MATCH-STOCK.csv.gz) | [目标](paths/MATCH-STOCK-targets.csv) | [成交](paths/MATCH-STOCK-orders.csv.gz) |
| MATCH-VOL | [净值与持仓](paths/MATCH-VOL.csv.gz) | [目标](paths/MATCH-VOL-targets.csv) | [成交](paths/MATCH-VOL-orders.csv.gz) |
| QQQ | [净值与持仓](paths/QQQ.csv.gz) | [目标](paths/QQQ-targets.csv) | [成交](paths/QQQ-orders.csv.gz) |
| RB40 | [净值与持仓](paths/RB40.csv.gz) | [目标](paths/RB40-targets.csv) | [成交](paths/RB40-orders.csv.gz) |
| RB55 | [净值与持仓](paths/RB55.csv.gz) | [目标](paths/RB55-targets.csv) | [成交](paths/RB55-orders.csv.gz) |
| RB60 | [净值与持仓](paths/RB60.csv.gz) | [目标](paths/RB60-targets.csv) | [成交](paths/RB60-orders.csv.gz) |
| SPY | [净值与持仓](paths/SPY.csv.gz) | [目标](paths/SPY-targets.csv) | [成交](paths/SPY-orders.csv.gz) |
| TREND55 | [净值与持仓](paths/TREND55.csv.gz) | [目标](paths/TREND55-targets.csv) | [成交](paths/TREND55-orders.csv.gz) |
| WF-SELECT | [净值与持仓](paths/WF-SELECT.csv.gz) | [目标](paths/WF-SELECT-targets.csv) | [成交](paths/WF-SELECT-orders.csv.gz) |

## fixed-scale/paths 逐日结果、目标与成交

| 方案 | 逐日持仓与净值 | 目标权重 | 成交账本 |
|---|---|---|---|
| S90-J-MV | [净值与持仓](fixed-scale/paths/S90-J-MV.csv.gz) | [目标](fixed-scale/paths/S90-J-MV-targets.csv) | [成交](fixed-scale/paths/S90-J-MV-orders.csv.gz) |
| S90-J-TREND | [净值与持仓](fixed-scale/paths/S90-J-TREND.csv.gz) | [目标](fixed-scale/paths/S90-J-TREND-targets.csv) | [成交](fixed-scale/paths/S90-J-TREND-orders.csv.gz) |
| S90-RB40 | [净值与持仓](fixed-scale/paths/S90-RB40.csv.gz) | [目标](fixed-scale/paths/S90-RB40-targets.csv) | [成交](fixed-scale/paths/S90-RB40-orders.csv.gz) |
| S95-J-MV | [净值与持仓](fixed-scale/paths/S95-J-MV.csv.gz) | [目标](fixed-scale/paths/S95-J-MV-targets.csv) | [成交](fixed-scale/paths/S95-J-MV-orders.csv.gz) |
| S95-J-TREND | [净值与持仓](fixed-scale/paths/S95-J-TREND.csv.gz) | [目标](fixed-scale/paths/S95-J-TREND-targets.csv) | [成交](fixed-scale/paths/S95-J-TREND-orders.csv.gz) |
| S95-RB40 | [净值与持仓](fixed-scale/paths/S95-RB40.csv.gz) | [目标](fixed-scale/paths/S95-RB40-targets.csv) | [成交](fixed-scale/paths/S95-RB40-orders.csv.gz) |

## 源码

- [all_weather_rr2c.py](../../../../tools/market/all_weather_rr2c.py)
- [all_weather_rr2c_delivery.py](../../../../tools/market/all_weather_rr2c_delivery.py)
- [all_weather_rr2c_feasibility.py](../../../../tools/market/all_weather_rr2c_feasibility.py)
- [all_weather_rr2c_fixed_scale.py](../../../../tools/market/all_weather_rr2c_fixed_scale.py)
- [all_weather_rr2c_joint.py](../../../../tools/market/all_weather_rr2c_joint.py)
- [all_weather_rr2c_mechanisms.py](../../../../tools/market/all_weather_rr2c_mechanisms.py)
- [all_weather_rr2c_oracle.py](../../../../tools/market/all_weather_rr2c_oracle.py)
- [all_weather_rr2c_report.py](../../../../tools/market/all_weather_rr2c_report.py)
- [all_weather_rr2c_results.py](../../../../tools/market/all_weather_rr2c_results.py)
- [all_weather_rr2c_verify.py](../../../../tools/market/all_weather_rr2c_verify.py)
