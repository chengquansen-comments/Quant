# HKIPO Return Model R46 Train/Test Residual Alpha Search

- model_key: `r46_train_test_residual_alpha`
- mode: `train_test_holdout`
- leakage_guard_pass: `true`
- train_rows: `116`
- test_rows: `54`
- train_batch_count: `73`
- test_batch_count: `31`
- split_as_of_ms: `1770336000000`
- best_variant: `r46_boundary_swap_075`
- breakthrough_pass: `false`
- breakthrough_reason: `no_test_breakthrough_vs_r41_or_r45`

## Test Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 54 | 0.5874 | 0.8333 | 0.4533 | 0.7000 | 0.0000 | 439.31 | 589.74 |
| market_regime_prior_v2 | 54 | 0.4764 | 0.7222 | 0.4933 | 0.8333 | 0.4286 | 251.22 | 308.59 |
| r40_topk_boundary_demand_batch_tail_alpha | 54 | 0.5621 | 0.8519 | 0.6067 | 0.8000 | 0.2857 | 386.39 | 511.84 |
| r41_sparse_gated_r40_alpha | 54 | 0.5783 | 0.8333 | 0.4933 | 0.7333 | 0.1429 | 393.57 | 532.83 |
| r45_ev_scale_95_reference | 54 | 0.5783 | 0.8333 | 0.4933 | 0.7333 | 0.1429 | 377.38 | 505.84 |
| r46_boundary_swap_050 | 54 | 0.5776 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.61 | 565.25 |
| r46_boundary_swap_075 | 54 | 0.5773 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.13 | 564.23 |
| r46_conservative_alpha_050 | 54 | 0.5779 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 423.07 | 566.73 |
| r46_residual_alpha_025 | 54 | 0.5780 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 423.20 | 566.87 |
| r46_residual_alpha_050 | 54 | 0.5777 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.82 | 566.45 |
| r46_residual_alpha_075 | 54 | 0.5776 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.63 | 566.24 |
| r46_residual_alpha_100 | 54 | 0.5774 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.32 | 565.89 |
| r46_signed_alpha_050 | 54 | 0.5783 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 423.57 | 567.29 |
| r46_signed_boundary_swap_050 | 54 | 0.5783 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 423.57 | 567.29 |
| r46_strict_boundary_swap_050 | 54 | 0.5778 | 0.8333 | 0.4933 | 0.7333 | 0.0000 | 422.81 | 565.68 |

## Train Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r41_sparse_gated_r40_alpha | 116 | 0.3731 | 0.7069 | 0.4878 | 0.6429 | 0.5357 | 540.87 | 594.74 |
| r45_ev_scale_95_reference | 116 | 0.3731 | 0.7069 | 0.4878 | 0.6429 | 0.5357 | 529.26 | 583.01 |
| r46_boundary_swap_050 | 116 | 0.3726 | 0.7155 | 0.4313 | 0.6190 | 0.4643 | 521.09 | 619.20 |
| r46_boundary_swap_075 | 116 | 0.3724 | 0.7155 | 0.4313 | 0.6190 | 0.4643 | 520.68 | 619.11 |
| r46_conservative_alpha_050 | 116 | 0.3723 | 0.7155 | 0.4259 | 0.6190 | 0.4643 | 520.04 | 617.57 |
| r46_residual_alpha_025 | 116 | 0.3725 | 0.7155 | 0.4259 | 0.6190 | 0.4643 | 520.50 | 617.99 |
| r46_residual_alpha_050 | 116 | 0.3720 | 0.7069 | 0.4313 | 0.6190 | 0.4643 | 519.11 | 616.79 |
| r46_residual_alpha_075 | 116 | 0.3717 | 0.7069 | 0.4313 | 0.6190 | 0.4643 | 518.42 | 616.20 |
| r46_residual_alpha_100 | 116 | 0.3712 | 0.7069 | 0.4313 | 0.6190 | 0.4643 | 517.26 | 615.22 |
| r46_signed_alpha_050 | 116 | 0.3731 | 0.7069 | 0.4259 | 0.6190 | 0.4286 | 521.89 | 619.74 |
| r46_signed_boundary_swap_050 | 116 | 0.3731 | 0.7069 | 0.4259 | 0.6190 | 0.4286 | 521.89 | 619.74 |
| r46_strict_boundary_swap_050 | 116 | 0.3730 | 0.7155 | 0.4259 | 0.6190 | 0.4643 | 522.17 | 619.91 |

## Test Variant Diagnostics

| variant | adjusted | pos | neg | mean_abs_alpha | max_abs_alpha | topk_overlap_r41 | topk_overlap_actual | removed_fp | sacrificed_winners |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r46_boundary_swap_050 | 11 | 0 | 11 | 0.0027 | 0.0145 | 1.0000 | 0.7333 | 0 | 0 |
| r46_boundary_swap_075 | 17 | 5 | 12 | 0.0041 | 0.0217 | 1.0000 | 0.7333 | 0 | 0 |
| r46_conservative_alpha_050 | 16 | 0 | 16 | 0.0040 | 0.0116 | 1.0000 | 0.7333 | 0 | 0 |
| r46_residual_alpha_025 | 9 | 0 | 9 | 0.0030 | 0.0087 | 1.0000 | 0.7333 | 0 | 0 |
| r46_residual_alpha_050 | 27 | 9 | 18 | 0.0060 | 0.0174 | 1.0000 | 0.7333 | 0 | 0 |
| r46_residual_alpha_075 | 30 | 11 | 19 | 0.0075 | 0.0217 | 1.0000 | 0.7333 | 0 | 0 |
| r46_residual_alpha_100 | 38 | 16 | 22 | 0.0099 | 0.0290 | 1.0000 | 0.7333 | 0 | 0 |
| r46_signed_alpha_050 | 0 | 0 | 0 | 0.0000 | 0.0000 | 1.0000 | 0.7333 | 0 | 0 |
| r46_signed_boundary_swap_050 | 0 | 0 | 0 | 0.0000 | 0.0000 | 1.0000 | 0.7333 | 0 | 0 |
| r46_strict_boundary_swap_050 | 10 | 0 | 10 | 0.0022 | 0.0116 | 1.0000 | 0.7333 | 0 | 0 |

## Factor Summary

| factor | used_batches | pos | neg | avg_coef | avg_abs_coef | avg_abs_corr | avg_train_n |
|---|---:|---:|---:|---:|---:|---:|---:|
| recent_return_vol_adjusted | 8 | 0 | 8 | -0.1000 | 0.1000 | 0.1741 | 116.0 |

## Next Step

Treat R46 as a research-only train/test residual-alpha search. A passing result still requires segmented review before any frozen ParamPack or production variant; do not promote or publish automatically.
