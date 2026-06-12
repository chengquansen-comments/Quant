# HKIPO Decision Alpha Evaluation

- allocation_champion: `allocation champion #46`
- return_champion: `return champion #39`
- decision_champion: `decision champion #49`
- samples: `156`
- options: `4349`
- best_candidate: `exp_decision_same_batch_priority_v3`
- promotion_candidate: `false`
- promotion_reason: `top_k_hit_not_improved_5pp;ev_rank_not_improved_20pct`
- leakage_guard_pass: `true`

## Metrics

| model | selected | realized_net | net_error | ev_rank | topk_hit | loss_avoid | neg_selected | missed | same_batch_top1 | cap_eff_per_1m | active | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 81 | -195695.08 | 363240.31 | 0.0253 | 0.8148 | 0.3871 | 19 | 15 | 0.8228 | -207.12 | 0 | - |
| exp_decision_ev_rank_boundary_v1 | 81 | -195695.08 | 363240.31 | 0.0253 | 0.8148 | 0.3871 | 19 | 15 | 0.8228 | -207.12 | 6 | false |
| exp_decision_break_veto_v2 | 81 | -195695.08 | 363240.31 | 0.0253 | 0.8148 | 0.3871 | 19 | 15 | 0.8228 | -207.12 | 103 | false |
| exp_decision_same_batch_priority_v3 | 81 | -195695.08 | 363240.31 | 0.0260 | 0.8148 | 0.3871 | 19 | 15 | 0.8228 | -207.12 | 86 | false |
| exp_decision_allocation_uncertainty_v4 | 81 | -742809.69 | 353280.69 | -0.0170 | 0.7901 | 0.3750 | 25 | 17 | 0.7975 | -821.95 | 131 | false |
| exp_decision_combo_alpha_v5 | 81 | -732455.36 | 355164.95 | 0.0033 | 0.8025 | 0.3611 | 23 | 16 | 0.8101 | -803.45 | 131 | false |

## Diagnostics

- baseline_selected_negative_ipo_count: `19`
- best_selected_negative_ipo_count: `19`
- baseline_missed_winner_count: `15`
- best_missed_winner_count: `15`
- key_failure_modes: `top_k_not_improved;net_error_worse;ev_rank_lift_insufficient`

Next step: do not promote; keep current decision champion and retain diagnostics
