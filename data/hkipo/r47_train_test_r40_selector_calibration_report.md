# HKIPO Return Model R47 Train/Test R40 Selector Calibration

- model_key: `r47_train_test_r40_selector_calibration`
- mode: `train_test_holdout`
- leakage_guard_pass: `true`
- train_rows: `119`
- test_rows: `53`
- train_batch_count: `74`
- test_batch_count: `31`
- split_as_of_ms: `1770595200000`
- best_variant_train_selected: `r47_r40_selector_ev_scale_040_frozen`
- diagnostic_best_test_variant: `r47_r40_ev_scale_052`
- frozen_variant: `r47_r40_selector_ev_scale_040_frozen`
- frozen_guard_pass: `false`
- frozen_guard_reason: `segment_guard=offer_size_bucket/large:calibration_worse_than_r40;public_demand_bucket/extreme:calibration_worse_than_r40;public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;calibration_far_from_r45;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45`
- segment_guard_pass: `false`
- segment_guard_reason: `offer_size_bucket/large:calibration_worse_than_r40;public_demand_bucket/extreme:calibration_worse_than_r40;public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;calibration_far_from_r45;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45`
- breakthrough_pass: `false`
- breakthrough_reason: `segment_guard=offer_size_bucket/large:calibration_worse_than_r40;public_demand_bucket/extreme:calibration_worse_than_r40;public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;calibration_far_from_r45;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45`

## Test Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 53 | 0.6048 | 0.8491 | 0.4533 | 0.6333 | 0.0000 | 435.76 | 590.40 |
| market_regime_prior_v2 | 53 | 0.4732 | 0.6981 | 0.3933 | 0.8333 | 0.4286 | 239.69 | 289.94 |
| r40_topk_boundary_demand_batch_tail_alpha | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 386.88 | 510.40 |
| r41_sparse_gated_r40_alpha | 53 | 0.5957 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 401.90 | 536.17 |
| r45_ev_scale_95_reference | 53 | 0.5957 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 386.12 | 510.03 |
| r47_r40_selector_ev_scale_040_frozen | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 316.48 | 422.02 |
| r47_r40_ev_scale_052 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 313.32 | 415.23 |

## All Test Variants

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r47_r40_65_r41_35_ev_scale_095 | 53 | 0.5667 | 0.8491 | 0.6267 | 0.7333 | 0.1429 | 375.74 | 492.17 |
| r47_r40_75_r41_25_ev_scale_090 | 53 | 0.5616 | 0.8679 | 0.6400 | 0.7333 | 0.2857 | 365.46 | 474.92 |
| r47_r40_75_r41_25_ev_scale_095 | 53 | 0.5667 | 0.8679 | 0.6400 | 0.7333 | 0.2857 | 375.71 | 492.02 |
| r47_r40_85_r41_15_ev_scale_090 | 53 | 0.5617 | 0.8679 | 0.6400 | 0.7333 | 0.2857 | 365.44 | 474.78 |
| r47_r40_85_r41_15_ev_scale_095 | 53 | 0.5668 | 0.8679 | 0.6400 | 0.7333 | 0.2857 | 375.69 | 491.87 |
| r47_r40_ev_scale_045 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 314.17 | 417.49 |
| r47_r40_ev_scale_050 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 313.37 | 415.54 |
| r47_r40_ev_scale_052 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 313.32 | 415.23 |
| r47_r40_ev_scale_055 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 315.11 | 415.35 |
| r47_r40_ev_scale_058 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 317.93 | 415.47 |
| r47_r40_ev_scale_060 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 319.82 | 415.55 |
| r47_r40_ev_scale_062 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 321.70 | 415.64 |
| r47_r40_ev_scale_065 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 324.66 | 415.76 |
| r47_r40_ev_scale_068 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 327.98 | 415.89 |
| r47_r40_ev_scale_070 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 330.20 | 415.97 |
| r47_r40_ev_scale_075 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 337.39 | 426.26 |
| r47_r40_ev_scale_080 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 345.45 | 441.33 |
| r47_r40_ev_scale_082 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 349.08 | 447.36 |
| r47_r40_ev_scale_085 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 355.15 | 457.49 |
| r47_r40_ev_scale_088 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 361.30 | 467.74 |
| r47_r40_ev_scale_090 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 365.40 | 474.57 |
| r47_r40_ev_scale_092 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 369.50 | 481.40 |
| r47_r40_ev_scale_095 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 375.65 | 491.65 |
| r47_r40_ev_scale_098 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 381.93 | 502.14 |
| r47_r40_ev_scale_100 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 386.88 | 510.40 |
| r47_r40_ev_scale_105 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 400.88 | 532.86 |
| r47_r40_ev_scale_110 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 418.89 | 558.62 |
| r47_r40_rank_r41_curve_090 | 53 | 0.6105 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 369.40 | 484.35 |
| r47_r40_rank_r41_curve_095 | 53 | 0.6185 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 384.82 | 509.97 |
| r47_r40_rank_r41_curve_098 | 53 | 0.6239 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 394.25 | 525.64 |
| r47_r40_rank_r45_curve_085 | 53 | 0.6045 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 348.48 | 447.25 |
| r47_r40_rank_r45_curve_088 | 53 | 0.6057 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 354.29 | 458.40 |
| r47_r40_rank_r45_curve_090 | 53 | 0.6068 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 358.43 | 465.84 |
| r47_r40_rank_r45_curve_092 | 53 | 0.6083 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 362.84 | 473.27 |
| r47_r40_rank_r45_curve_095 | 53 | 0.6108 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 370.15 | 485.61 |
| r47_r40_rank_r45_curve_098 | 53 | 0.6150 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 378.85 | 500.05 |
| r47_r40_rank_r45_curve_100 | 53 | 0.6185 | 0.8679 | 0.6400 | 0.7333 | 0.1429 | 384.82 | 509.97 |
| r47_r40_return_ev_scale_080 | 53 | 0.5548 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 353.27 | 452.95 |
| r47_r40_return_ev_scale_085 | 53 | 0.5590 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 363.30 | 470.45 |
| r47_r40_return_ev_scale_088 | 53 | 0.5622 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 369.74 | 481.18 |
| r47_r40_return_ev_scale_090 | 53 | 0.5643 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 374.03 | 488.33 |
| r47_r40_return_ev_scale_092 | 53 | 0.5664 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 378.32 | 495.48 |
| r47_r40_return_ev_scale_095 | 53 | 0.5698 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 384.82 | 506.29 |
| r47_r40_return_ev_scale_098 | 53 | 0.5759 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 393.46 | 520.51 |
| r47_r40_selector_ev_scale_040_frozen | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 316.48 | 422.02 |

## Train Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r40_topk_boundary_demand_batch_tail_alpha | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 634.43 | 614.05 |
| r41_sparse_gated_r40_alpha | 119 | 0.3738 | 0.7143 | 0.5058 | 0.6591 | 0.5357 | 540.18 | 605.77 |
| r45_ev_scale_95_reference | 119 | 0.3738 | 0.7143 | 0.5058 | 0.6591 | 0.5357 | 527.87 | 592.81 |
| r47_r40_selector_ev_scale_040_frozen | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 466.85 | 488.39 |

## Test Variant Diagnostics

| variant | kind | adjusted | mean_abs_ev | max_abs_ev | topk_r40 | topk_actual | removed_fp_r40 | sacrificed_winners_r40 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| r47_r40_65_r41_35_ev_scale_095 | r40_r41_blend | 53 | 24.51 | 98.49 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_75_r41_25_ev_scale_090 | r40_r41_blend | 53 | 46.45 | 208.47 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_75_r41_25_ev_scale_095 | r40_r41_blend | 53 | 22.13 | 98.28 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_85_r41_15_ev_scale_090 | r40_r41_blend | 53 | 47.88 | 212.76 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_85_r41_15_ev_scale_095 | r40_r41_blend | 53 | 22.86 | 102.80 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_045 | r40_ev_scale | 53 | 281.67 | 1238.34 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_050 | r40_ev_scale | 53 | 256.07 | 1125.77 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_052 | r40_ev_scale | 53 | 245.82 | 1080.73 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_055 | r40_ev_scale | 53 | 230.46 | 1013.19 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_058 | r40_ev_scale | 53 | 215.09 | 945.64 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_060 | r40_ev_scale | 53 | 204.85 | 900.61 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_062 | r40_ev_scale | 53 | 194.61 | 855.58 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_065 | r40_ev_scale | 53 | 179.25 | 788.04 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_068 | r40_ev_scale | 53 | 163.88 | 720.49 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_070 | r40_ev_scale | 53 | 153.64 | 675.46 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_075 | r40_ev_scale | 53 | 128.03 | 562.88 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_080 | r40_ev_scale | 53 | 102.43 | 450.31 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_082 | r40_ev_scale | 53 | 92.18 | 405.28 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_085 | r40_ev_scale | 53 | 76.82 | 337.73 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_088 | r40_ev_scale | 53 | 61.46 | 270.18 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_090 | r40_ev_scale | 53 | 51.21 | 225.15 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_092 | r40_ev_scale | 53 | 40.97 | 180.12 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_095 | r40_ev_scale | 53 | 25.61 | 112.58 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_098 | r40_ev_scale | 52 | 10.24 | 45.03 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_100 | r40_ev_scale | 0 | 0.00 | 0.00 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_105 | r40_ev_scale | 53 | 25.61 | 112.58 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_ev_scale_110 | r40_ev_scale | 53 | 51.21 | 225.15 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r41_curve_090 | r40_rank_r41_curve | 53 | 58.14 | 257.54 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r41_curve_095 | r40_rank_r41_curve | 53 | 57.55 | 324.16 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r41_curve_098 | r40_rank_r41_curve | 53 | 59.65 | 405.49 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_085 | r40_rank_r45_curve | 53 | 84.52 | 383.46 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_088 | r40_rank_r45_curve | 53 | 72.24 | 319.63 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_090 | r40_rank_r45_curve | 53 | 66.31 | 277.08 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_092 | r40_rank_r45_curve | 53 | 62.19 | 257.50 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_095 | r40_rank_r45_curve | 53 | 57.92 | 257.55 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_098 | r40_rank_r45_curve | 53 | 56.97 | 272.64 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_rank_r45_curve_100 | r40_rank_r45_curve | 53 | 57.55 | 324.16 | 1.0000 | 0.7333 | 0 | 0 |
| r47_r40_return_ev_scale_080 | r40_return_ev_scale | 53 | 93.38 | 415.28 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_085 | r40_return_ev_scale | 53 | 67.21 | 304.25 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_088 | r40_return_ev_scale | 53 | 51.70 | 237.62 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_090 | r40_return_ev_scale | 53 | 44.10 | 193.21 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_092 | r40_return_ev_scale | 53 | 36.76 | 148.79 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_095 | r40_return_ev_scale | 53 | 29.16 | 173.15 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_return_ev_scale_098 | r40_return_ev_scale | 53 | 24.86 | 249.71 | 0.9333 | 0.6667 | 0 | 1 |
| r47_r40_selector_ev_scale_040_frozen | r40_selector_ev_scale_frozen | 53 | 307.28 | 1350.92 | 1.0000 | 0.7333 | 0 | 0 |

## Segment Audit

| split | segment | bucket | count | guarded | pass | r40_topk | r47_topk | r40_net | r47_net | r40_port | r47_port | reason |
|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| test | allocation_mechanism | unknown | 53 | true | true | 0.7333 | 0.7333 | 386.88 | 316.48 | 510.40 | 422.02 | segment_guard_pass |
| test | industry | Advanced hardware and software | 11 | true | true | 0.0000 | 0.0000 | 288.57 | 232.80 | 288.57 | 232.80 | segment_guard_pass |
| test | industry | Advanced materials | 1 | false | true | 0.0000 | 0.0000 | 2.25 | 4.89 | 2.25 | 4.89 | sample_below_guard_floor |
| test | industry | Application Software | 1 | false | true | 0.0000 | 0.0000 | 806.92 | 322.77 | 806.92 | 322.77 | sample_below_guard_floor |
| test | industry | Auto Parts & Equipment | 1 | false | true | 0.0000 | 0.0000 | 1863.86 | 1235.14 | 1863.86 | 1235.14 | sample_below_guard_floor |
| test | industry | Battery Products | 1 | false | true | 0.0000 | 0.0000 | 604.78 | 241.91 | 604.78 | 241.91 | sample_below_guard_floor |
| test | industry | Beauty & Toiletries Products Retail | 1 | false | true | 0.0000 | 0.0000 | 350.47 | 299.51 | 350.47 | 299.51 | sample_below_guard_floor |
| test | industry | Biotechnology - Biopharmaceuticals | 1 | false | true | 0.0000 | 0.0000 | 147.71 | 37.02 | 147.71 | 37.02 | sample_below_guard_floor |
| test | industry | Biotechnology - Medical Devices | 1 | false | true | 0.0000 | 0.0000 | 101.47 | 486.69 | 101.47 | 486.69 | sample_below_guard_floor |
| test | industry | Biotechnology - Pharmaceuticals | 4 | true | true | 0.0000 | 0.0000 | 651.86 | 302.48 | 651.86 | 302.48 | segment_guard_pass |
| test | industry | CCUS / Low-carbon products | 1 | false | true | 0.0000 | 0.0000 | 67.05 | 96.30 | 67.05 | 96.30 | sample_below_guard_floor |
| test | industry | Computer Storage & Peripherals | 2 | false | true | 0.0000 | 0.0000 | 652.24 | 639.64 | 652.24 | 639.64 | sample_below_guard_floor |
| test | industry | Electrical Components & Equipment | 2 | false | true | 0.0000 | 0.0000 | 155.70 | 165.26 | 155.70 | 165.26 | sample_below_guard_floor |
| test | industry | Electronic Equipment & Instruments | 1 | false | true | 0.0000 | 0.0000 | 0.43 | 80.82 | 0.43 | 80.82 | sample_below_guard_floor |
| test | industry | Health Care Equipment | 2 | false | true | 0.0000 | 0.0000 | 56.81 | 51.83 | 56.81 | 51.83 | sample_below_guard_floor |
| test | industry | IT Consulting & Other Services | 2 | false | true | 0.0000 | 0.0000 | 263.06 | 97.69 | 263.06 | 97.69 | sample_below_guard_floor |
| test | industry | Industrial Machinery | 1 | false | true | 0.0000 | 0.0000 | 106.76 | 24.20 | 106.76 | 24.20 | sample_below_guard_floor |
| test | industry | Leisure Products | 2 | false | true | 0.0000 | 0.0000 | 219.70 | 220.67 | 219.70 | 220.67 | sample_below_guard_floor |
| test | industry | Metal & Glass & Plastic Packaging | 1 | false | true | 0.0000 | 0.0000 | 0.44 | 0.27 | 0.44 | 0.27 | sample_below_guard_floor |
| test | industry | New energy and environmental protection | 1 | false | true | 0.0000 | 0.0000 | 1848.53 | 2542.66 | 1848.53 | 2542.66 | sample_below_guard_floor |
| test | industry | Next-generation information technology | 3 | false | true | 0.0000 | 0.0000 | 78.07 | 351.68 | 78.07 | 351.68 | sample_below_guard_floor |
| test | industry | Offshore wind power equipment | 1 | false | true | 0.0000 | 0.0000 | 323.72 | 129.49 | 323.72 | 129.49 | sample_below_guard_floor |
| test | industry | Packaged Foods | 1 | false | true | 0.0000 | 0.0000 | 862.22 | 344.89 | 862.22 | 344.89 | sample_below_guard_floor |
| test | industry | Pharmaceuticals | 1 | false | true | 0.0000 | 0.0000 | 27.23 | 43.36 | 27.23 | 43.36 | sample_below_guard_floor |
| test | industry | Printed Circuit Boards | 2 | false | true | 0.0000 | 0.0000 | 392.94 | 170.09 | 392.94 | 170.09 | sample_below_guard_floor |
| test | industry | Semiconductors & Semiconductor Equipment | 5 | true | true | 1.0000 | 1.0000 | 691.56 | 529.28 | 589.07 | 551.45 | segment_guard_pass |
| test | industry | Smartphone | 1 | false | true | 0.0000 | 0.0000 | 110.27 | 263.89 | 110.27 | 263.89 | sample_below_guard_floor |
| test | industry | Telecommunications & Networking Equipment | 2 | false | true | 0.0000 | 0.0000 | 163.03 | 228.43 | 163.03 | 228.43 | sample_below_guard_floor |
| test | ipo_market_phase | hot | 17 | true | true | 0.8333 | 0.8333 | 433.81 | 368.95 | 631.16 | 557.43 | segment_guard_pass |
| test | ipo_market_phase | hot_top_tail | 36 | true | true | 0.6667 | 0.6667 | 364.72 | 291.70 | 468.39 | 374.92 | segment_guard_pass |
| test | margin_demand_bucket | unknown | 53 | true | true | 0.7333 | 0.7333 | 386.88 | 316.48 | 510.40 | 422.02 | segment_guard_pass |
| test | market_state | hot | 53 | true | true | 0.7333 | 0.7333 | 386.88 | 316.48 | 510.40 | 422.02 | segment_guard_pass |
| test | offer_size_bucket | large | 11 | true | false | 1.0000 | 1.0000 | 446.40 | 500.16 | 380.88 | 506.11 | calibration_worse_than_r40 |
| test | offer_size_bucket | medium | 40 | true | true | 0.6364 | 0.6364 | 368.29 | 273.16 | 478.70 | 341.02 | segment_guard_pass |
| test | offer_size_bucket | small | 2 | false | true | 0.0000 | 0.0000 | 431.33 | 172.58 | 431.33 | 172.58 | sample_below_guard_floor |
| test | offer_to_market_cap | high_float | 42 | true | true | 0.7273 | 0.7273 | 371.07 | 329.64 | 470.52 | 399.15 | segment_guard_pass |
| test | offer_to_market_cap | mid_float | 9 | true | true | 0.0000 | 0.0000 | 505.57 | 269.12 | 505.57 | 269.12 | segment_guard_pass |
| test | offer_to_market_cap | unknown | 2 | false | true | 0.0000 | 0.0000 | 184.88 | 253.16 | 184.88 | 253.16 | sample_below_guard_floor |
| test | public_demand_bucket | extreme | 18 | true | false | 1.0000 | 1.0000 | 119.33 | 179.12 | 111.01 | 196.45 | calibration_worse_than_r40 |
| test | public_demand_bucket | high | 12 | true | false | 1.0000 | 1.0000 | 369.21 | 481.14 | 402.74 | 517.53 | calibration_worse_than_r40;calibration_far_from_r45 |
| test | public_demand_bucket | low | 8 | true | true | 0.0000 | 0.0000 | 775.34 | 385.18 | 775.34 | 385.18 | segment_guard_pass |
| test | public_demand_bucket | mid | 8 | true | false | 0.0000 | 0.0000 | 148.19 | 259.85 | 148.19 | 259.85 | calibration_worse_than_r40;calibration_far_from_r45 |
| test | public_demand_bucket | unknown | 7 | true | true | 0.0000 | 0.0000 | 934.00 | 373.60 | 1143.61 | 457.44 | segment_guard_pass |
| test | same_batch_count | crowded | 8 | true | true | 1.0000 | 1.0000 | 229.65 | 237.21 | 665.06 | 617.59 | segment_guard_pass |
| test | same_batch_count | single | 16 | true | true | 0.0000 | 0.0000 | 410.21 | 361.16 | 410.21 | 361.16 | segment_guard_pass |
| test | same_batch_count | two_to_three | 29 | true | true | 0.6923 | 0.6923 | 417.38 | 313.69 | 609.90 | 466.84 | segment_guard_pass |
| test | same_batch_offer_share | lead_share | 33 | true | true | 0.2500 | 0.2500 | 450.31 | 374.63 | 468.38 | 392.82 | segment_guard_pass |
| test | same_batch_offer_share | mid_share | 14 | true | true | 0.6667 | 0.6667 | 345.19 | 189.43 | 433.78 | 232.64 | segment_guard_pass |
| test | same_batch_offer_share | small_share | 6 | true | false | 1.0000 | 1.0000 | 135.29 | 293.05 | 89.95 | 243.03 | calibration_worse_than_r40;calibration_far_from_r45 |
| test | specialist_18c | false | 53 | true | true | 0.7333 | 0.7333 | 386.88 | 316.48 | 510.40 | 422.02 | segment_guard_pass |
| test | sponsor_score | mid | 13 | true | true | 1.0000 | 1.0000 | 176.84 | 124.11 | 185.43 | 118.76 | segment_guard_pass |
| test | sponsor_score | strong | 40 | true | true | 0.7778 | 0.7778 | 455.15 | 379.00 | 551.96 | 459.46 | segment_guard_pass |
| train | allocation_mechanism | unknown | 119 | true | true | 0.6591 | 0.6591 | 634.43 | 466.85 | 614.05 | 488.39 | segment_guard_pass |
| train | industry | Advanced hardware and software | 9 | true | false | 0.0000 | 0.0000 | 365.70 | 472.77 | 365.70 | 472.77 | calibration_worse_than_r40;calibration_far_from_r45 |
| train | industry | Advertising | 1 | false | true | 0.0000 | 0.0000 | 844.96 | 1045.98 | 844.96 | 1045.98 | sample_below_guard_floor |
| train | industry | Aluminum | 2 | false | true | 0.0000 | 0.0000 | 969.39 | 589.27 | 969.39 | 589.27 | sample_below_guard_floor |
| train | industry | Application Software | 2 | false | true | 0.0000 | 0.0000 | 395.06 | 166.65 | 395.06 | 166.65 | sample_below_guard_floor |
| train | industry | Auto Parts & Equipment | 3 | false | true | 0.0000 | 0.0000 | 187.45 | 204.21 | 187.45 | 204.21 | sample_below_guard_floor |
| train | industry | Automobile Manufacturers | 2 | false | true | 0.0000 | 0.0000 | 89.09 | 34.53 | 89.09 | 34.53 | sample_below_guard_floor |
| train | industry | Battery Products | 4 | false | true | 0.0000 | 0.0000 | 1170.38 | 633.19 | 1170.38 | 633.19 | sample_below_guard_floor |
| train | industry | Beauty & Toiletries Products and Services | 2 | false | true | 0.0000 | 0.0000 | 132.48 | 15.92 | 132.48 | 15.92 | sample_below_guard_floor |
| train | industry | Beverages (Non-alcoholic) | 4 | false | true | 0.0000 | 0.0000 | 846.16 | 536.24 | 846.16 | 536.24 | sample_below_guard_floor |
| train | industry | Biotechnology - Medical Devices | 1 | false | true | 0.0000 | 0.0000 | 35.21 | 3.88 | 35.21 | 3.88 | sample_below_guard_floor |
| train | industry | Biotechnology - Pharmaceuticals | 16 | true | true | 0.0000 | 0.0000 | 1011.34 | 859.56 | 1011.34 | 859.56 | segment_guard_pass |
| train | industry | Building Construction | 1 | false | true | 0.0000 | 0.0000 | 45.34 | 21.62 | 45.34 | 21.62 | sample_below_guard_floor |
| train | industry | Children's and Infant Products | 2 | false | true | 0.0000 | 0.0000 | 154.85 | 4.93 | 154.85 | 4.93 | sample_below_guard_floor |
| train | industry | Commercial & Professional Services | 1 | false | true | 0.0000 | 0.0000 | 1243.43 | 497.37 | 1243.43 | 497.37 | sample_below_guard_floor |
| train | industry | Computer Storage & Peripherals | 1 | false | true | 0.0000 | 0.0000 | 157.71 | 242.46 | 157.71 | 242.46 | sample_below_guard_floor |
| train | industry | Consumer Electronics | 1 | false | true | 0.0000 | 0.0000 | 463.03 | 186.15 | 463.03 | 186.15 | sample_below_guard_floor |
| train | industry | Diversified Chemicals | 2 | false | true | 0.0000 | 0.0000 | 550.25 | 196.65 | 550.25 | 196.65 | sample_below_guard_floor |
| train | industry | Diversified Metals & Minerals | 4 | false | true | 0.0000 | 0.0000 | 211.39 | 230.07 | 211.39 | 230.07 | sample_below_guard_floor |
| train | industry | Education Services | 1 | false | true | 0.0000 | 0.0000 | 49.74 | 178.28 | 49.74 | 178.28 | sample_below_guard_floor |
| train | industry | Electrical Components & Equipment | 2 | false | true | 0.0000 | 0.0000 | 82.19 | 41.36 | 82.19 | 41.36 | sample_below_guard_floor |
| train | industry | Food Additives | 2 | false | true | 0.0000 | 0.0000 | 183.07 | 123.56 | 183.07 | 123.56 | sample_below_guard_floor |
| train | industry | Gold & Precious Metals | 1 | false | true | 0.0000 | 0.0000 | 1296.17 | 3459.07 | 1296.17 | 3459.07 | sample_below_guard_floor |
| train | industry | Health Care Services | 6 | false | true | 0.0000 | 0.0000 | 433.80 | 627.02 | 433.80 | 627.02 | sample_below_guard_floor |
| train | industry | Health Care Supplies | 1 | false | true | 0.0000 | 0.0000 | 1433.53 | 1421.60 | 1433.53 | 1421.60 | sample_below_guard_floor |
| train | industry | Heavy Electrical Equipment | 1 | false | true | 0.0000 | 0.0000 | 1573.36 | 701.34 | 1573.36 | 701.34 | sample_below_guard_floor |
| train | industry | Household Appliances | 2 | false | true | 0.0000 | 0.0000 | 274.63 | 94.71 | 274.63 | 94.71 | sample_below_guard_floor |
| train | industry | Hypermarkets, Supermarkets & Convenience Stores | 1 | false | true | 0.0000 | 0.0000 | 47.15 | 18.86 | 47.15 | 18.86 | sample_below_guard_floor |
| train | industry | Industrial Machinery | 1 | false | true | 0.0000 | 0.0000 | 11.01 | 23.38 | 11.01 | 23.38 | sample_below_guard_floor |
| train | industry | Investment Banking & Brokerage | 1 | false | true | 0.0000 | 0.0000 | 2158.56 | 6.58 | 2158.56 | 6.58 | sample_below_guard_floor |
| train | industry | Investment Holdings & Assets Management | 1 | false | true | 0.0000 | 0.0000 | 295.98 | 119.47 | 295.98 | 119.47 | sample_below_guard_floor |
| train | industry | Leisure Products | 2 | false | true | 0.0000 | 0.0000 | 2.92 | 2.32 | 2.92 | 2.32 | sample_below_guard_floor |
| train | industry | Life & Health Insurance | 1 | false | true | 0.0000 | 0.0000 | 1248.92 | 521.08 | 1248.92 | 521.08 | sample_below_guard_floor |
| train | industry | Multi-line Insurance | 1 | false | true | 0.0000 | 0.0000 | 209.20 | 114.60 | 209.20 | 114.60 | sample_below_guard_floor |
| train | industry | New energy and environmental protection | 1 | false | true | 0.0000 | 0.0000 | 332.29 | 770.21 | 332.29 | 770.21 | sample_below_guard_floor |
| train | industry | Next-generation information technology | 3 | false | true | 0.0000 | 0.0000 | 646.50 | 355.50 | 646.50 | 355.50 | sample_below_guard_floor |
| train | industry | Packaged Foods | 3 | false | true | 0.0000 | 0.0000 | 511.88 | 564.86 | 511.88 | 564.86 | sample_below_guard_floor |
| train | industry | Paper Packaging | 1 | false | true | 0.0000 | 0.0000 | 1040.08 | 1090.00 | 1040.08 | 1090.00 | sample_below_guard_floor |
| train | industry | Personal Products | 1 | false | true | 0.0000 | 0.0000 | 429.39 | 315.76 | 429.39 | 315.76 | sample_below_guard_floor |
| train | industry | Pharmaceuticals | 5 | false | true | 0.0000 | 0.0000 | 69.92 | 96.98 | 69.92 | 96.98 | sample_below_guard_floor |
| train | industry | Poultry, Meat and Seafood | 1 | false | true | 0.0000 | 0.0000 | 411.45 | 255.78 | 411.45 | 255.78 | sample_below_guard_floor |
| train | industry | Printed Circuit Boards | 1 | false | true | 0.0000 | 0.0000 | 1587.21 | 253.04 | 1587.21 | 253.04 | sample_below_guard_floor |
| train | industry | Restaurants | 2 | false | true | 0.0000 | 0.0000 | 459.72 | 132.88 | 459.72 | 132.88 | sample_below_guard_floor |
| train | industry | Semiconductors & Semiconductor Equipment | 7 | false | true | 0.0000 | 0.0000 | 1887.50 | 1113.43 | 1789.96 | 964.15 | sample_below_guard_floor |
| train | industry | Smartphone | 1 | false | true | 0.0000 | 0.0000 | 1.36 | 0.05 | 1.36 | 0.05 | sample_below_guard_floor |
| train | industry | Systems Software | 1 | false | true | 0.0000 | 0.0000 | 241.14 | 350.86 | 241.14 | 350.86 | sample_below_guard_floor |
| train | industry | Telecommunication Services | 2 | false | true | 0.0000 | 0.0000 | 873.27 | 355.38 | 873.27 | 355.38 | sample_below_guard_floor |
| train | industry | Telecommunications & Networking Equipment | 1 | false | true | 0.0000 | 0.0000 | 166.94 | 223.55 | 166.94 | 223.55 | sample_below_guard_floor |
| train | industry | Tourism | 1 | false | true | 0.0000 | 0.0000 | 138.51 | 82.73 | 138.51 | 82.73 | sample_below_guard_floor |
| train | industry | Trucking | 3 | false | true | 1.0000 | 1.0000 | 989.49 | 274.82 | 966.46 | 232.34 | sample_below_guard_floor |
| train | industry | Watch & Jewellery | 2 | false | true | 0.0000 | 0.0000 | 71.91 | 137.94 | 71.91 | 137.94 | sample_below_guard_floor |
| train | industry | e-Commerce & Internet Services | 1 | false | true | 0.0000 | 0.0000 | 2.31 | 14.74 | 2.31 | 14.74 | sample_below_guard_floor |
| train | ipo_market_phase | cold | 18 | true | true | 0.4000 | 0.4000 | 868.02 | 510.86 | 268.73 | 298.34 | segment_guard_pass |
| train | ipo_market_phase | hot | 38 | true | true | 0.7222 | 0.7222 | 530.31 | 395.13 | 564.14 | 410.03 | segment_guard_pass |
| train | ipo_market_phase | hot_top_tail | 52 | true | true | 0.7500 | 0.7500 | 364.39 | 340.72 | 312.55 | 337.54 | segment_guard_pass |
| train | ipo_market_phase | neutral | 11 | true | true | 0.0000 | 0.0000 | 1888.40 | 1238.88 | 1888.40 | 1238.88 | segment_guard_pass |
| train | margin_demand_bucket | unknown | 119 | true | true | 0.6591 | 0.6591 | 634.43 | 466.85 | 614.05 | 488.39 | segment_guard_pass |
| train | market_state | cold | 18 | true | true | 0.4000 | 0.4000 | 868.02 | 510.86 | 268.73 | 298.34 | segment_guard_pass |
| train | market_state | hot | 90 | true | true | 0.7353 | 0.7353 | 434.44 | 363.70 | 406.89 | 364.72 | segment_guard_pass |
| train | market_state | neutral | 11 | true | true | 0.0000 | 0.0000 | 1888.40 | 1238.88 | 1888.40 | 1238.88 | segment_guard_pass |
| train | offer_size_bucket | large | 33 | true | true | 0.5000 | 0.5000 | 902.33 | 647.82 | 623.41 | 519.95 | segment_guard_pass |
| train | offer_size_bucket | medium | 71 | true | true | 0.6923 | 0.6923 | 606.28 | 449.44 | 645.35 | 469.95 | segment_guard_pass |
| train | offer_size_bucket | small | 15 | true | true | 1.0000 | 1.0000 | 178.29 | 151.14 | 180.15 | 156.29 | segment_guard_pass |
| train | offer_to_market_cap | high_float | 100 | true | true | 0.6842 | 0.6842 | 619.75 | 465.19 | 582.94 | 492.51 | segment_guard_pass |
| train | offer_to_market_cap | mid_float | 16 | true | true | 0.0000 | 0.0000 | 473.20 | 380.50 | 339.90 | 271.93 | segment_guard_pass |
| train | offer_to_market_cap | unknown | 3 | false | true | 0.0000 | 0.0000 | 1983.39 | 982.97 | 1983.39 | 982.97 | sample_below_guard_floor |
| train | public_demand_bucket | extreme | 26 | true | true | 1.0000 | 1.0000 | 180.28 | 117.55 | 187.48 | 122.25 | segment_guard_pass |
| train | public_demand_bucket | high | 25 | true | false | 0.6667 | 0.6667 | 237.98 | 318.68 | 263.25 | 356.13 | calibration_worse_than_r40;calibration_far_from_r45 |
| train | public_demand_bucket | low | 35 | true | true | 0.3750 | 0.3750 | 1382.00 | 838.82 | 1169.79 | 773.30 | segment_guard_pass |
| train | public_demand_bucket | mid | 33 | true | true | 0.7500 | 0.7500 | 499.70 | 459.81 | 531.25 | 501.87 | segment_guard_pass |
| train | same_batch_count | crowded | 29 | true | true | 0.5833 | 0.5833 | 776.87 | 498.99 | 272.87 | 364.28 | segment_guard_pass |
| train | same_batch_count | single | 52 | true | true | 0.0000 | 0.0000 | 717.39 | 508.48 | 717.39 | 508.48 | segment_guard_pass |
| train | same_batch_count | two_to_three | 38 | true | true | 0.6875 | 0.6875 | 412.19 | 385.37 | 406.11 | 469.62 | segment_guard_pass |
| train | same_batch_offer_share | lead_share | 72 | true | true | 1.0000 | 1.0000 | 700.58 | 498.30 | 705.76 | 502.01 | segment_guard_pass |
| train | same_batch_offer_share | mid_share | 23 | true | true | 0.5000 | 0.5000 | 787.19 | 623.93 | 378.11 | 308.73 | segment_guard_pass |
| train | same_batch_offer_share | small_share | 24 | true | true | 0.6667 | 0.6667 | 289.57 | 221.97 | 150.59 | 174.17 | segment_guard_pass |
| train | specialist_18c | false | 119 | true | true | 0.6591 | 0.6591 | 634.43 | 466.85 | 614.05 | 488.39 | segment_guard_pass |
| train | sponsor_score | mid | 22 | true | true | 1.0000 | 1.0000 | 321.24 | 231.37 | 336.74 | 242.74 | segment_guard_pass |
| train | sponsor_score | strong | 97 | true | true | 0.5938 | 0.5938 | 705.46 | 520.26 | 688.60 | 527.17 | segment_guard_pass |

## Next Step

Treat R47 as a research-only frozen selector-calibration candidate. The frozen variant separates the R40 rank selector from EV magnitude calibration and now carries segment-level audit output; any production use still requires manual review and must not promote or publish automatically.
