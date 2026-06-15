# HKIPO Return Model R48 Train/Test Segment Scale Calibration

- model_key: `r48_train_test_segment_scale_calibration`
- mode: `train_test_holdout`
- leakage_guard_pass: `true`
- train_rows: `119`
- fit_rows: `89`
- validation_rows: `30`
- test_rows: `53`
- train_batch_count: `74`
- fit_batch_count: `63`
- validation_batch_count: `11`
- test_batch_count: `31`
- split_as_of_ms: `1770595200000`
- best_variant_validation_selected: `r48_segment_scale_public_high_085_mid_100`
- best_variant_selection_mode: `validation_score_plus_validation_segment_guard`
- diagnostic_best_test_variant: `r48_segment_scale_public_high_085`
- diagnostic_segment_guard_pass: `false`
- diagnostic_segment_guard_reason: `public_demand_bucket/mid:calibration_worse_than_r40`
- selected_segment_scale_count: `2`
- train_test_guard_pass: `true`
- train_test_guard_reason: `r48_train_test_guard_pass`
- segment_guard_pass: `true`
- segment_guard_reason: `segment_guard_pass_guarded_test_segments_26`
- breakthrough_pass: `true`
- breakthrough_reason: `r48_segment_scale_guard_pass`

## Test Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 53 | 0.6048 | 0.8491 | 0.4533 | 0.6333 | 0.0000 | 435.76 | 590.40 |
| market_regime_prior_v2 | 53 | 0.4732 | 0.6981 | 0.3933 | 0.8333 | 0.4286 | 239.69 | 289.94 |
| r40_topk_boundary_demand_batch_tail_alpha | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 386.88 | 510.40 |
| r41_sparse_gated_r40_alpha | 53 | 0.5957 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 401.90 | 536.17 |
| r45_ev_scale_95_reference | 53 | 0.5957 | 0.8491 | 0.4933 | 0.6667 | 0.1429 | 386.12 | 510.03 |
| r48_segment_scale_public_high_085_mid_100 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 295.51 | 339.77 |
| r48_segment_scale_public_high_085 | 53 | 0.5800 | 0.8491 | 0.9200 | 0.8667 | 0.2857 | 306.32 | 370.57 |

## All Test Variants

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r48_segment_scale_convex_custom_085_100 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 307.32 | 344.75 |
| r48_segment_scale_convex_floor_070 | 53 | 0.5800 | 0.8491 | 0.6533 | 0.7333 | 0.2857 | 313.99 | 414.02 |
| r48_segment_scale_convex_floor_085 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 307.67 | 351.11 |
| r48_segment_scale_convex_floor_100 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 308.12 | 345.38 |
| r48_segment_scale_convex_tiered_085_070 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 307.67 | 351.11 |
| r48_segment_scale_convex_tiered_100_070 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 308.12 | 345.38 |
| r48_segment_scale_focus_s18_b55 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 327.56 | 434.96 |
| r48_segment_scale_public_high_085 | 53 | 0.5800 | 0.8491 | 0.9200 | 0.8667 | 0.2857 | 306.32 | 370.57 |
| r48_segment_scale_public_high_085_mid_100 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 295.51 | 339.77 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 298.70 | 342.25 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 53 | 0.5800 | 0.8491 | 0.7867 | 0.8000 | 0.2857 | 295.51 | 339.77 |
| r48_segment_scale_s12_b35 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 322.38 | 428.69 |
| r48_segment_scale_s18_b50 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 327.56 | 434.96 |
| r48_segment_scale_s24_b45 | 53 | 0.5800 | 0.8491 | 0.6400 | 0.7333 | 0.2857 | 327.56 | 434.96 |

## Validation Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r48_segment_scale_convex_custom_085_100 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 546.02 | 683.44 |
| r48_segment_scale_convex_floor_070 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 501.51 | 632.84 |
| r48_segment_scale_convex_floor_085 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 524.15 | 648.77 |
| r48_segment_scale_convex_floor_100 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 551.56 | 677.72 |
| r48_segment_scale_convex_tiered_085_070 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 524.15 | 648.77 |
| r48_segment_scale_convex_tiered_100_070 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 551.56 | 677.72 |
| r48_segment_scale_focus_s18_b55 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 486.04 | 645.86 |
| r48_segment_scale_public_high_085 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 463.34 | 568.08 |
| r48_segment_scale_public_high_085_mid_100 | 30 | 0.4254 | 0.7000 | 0.4548 | 0.5000 | 0.4000 | 483.33 | 585.72 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 30 | 0.4254 | 0.7000 | 0.4548 | 0.5000 | 0.4000 | 503.41 | 627.02 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 495.47 | 585.72 |
| r48_segment_scale_s12_b35 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 483.16 | 633.27 |
| r48_segment_scale_s18_b50 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 486.04 | 645.86 |
| r48_segment_scale_s24_b45 | 30 | 0.4254 | 0.7000 | 0.4357 | 0.5000 | 0.4000 | 486.04 | 645.86 |

## Validation Segment Guard

| variant | guarded_segments | failures | pass | selection_penalty | reason |
|---|---:|---:|---|---:|---|
| r48_segment_scale_convex_custom_085_100 | 17 | 2 | false | 0.4800 | offer_size_bucket/large:calibration_far_from_r45;offer_to_market_cap/high_float:calibration_far_from_r45 |
| r48_segment_scale_convex_floor_070 | 17 | 1 | false | 0.3000 | public_demand_bucket/high:calibration_worse_than_r40 |
| r48_segment_scale_convex_floor_085 | 17 | 1 | false | 0.3000 | offer_size_bucket/large:calibration_far_from_r45 |
| r48_segment_scale_convex_floor_100 | 17 | 2 | false | 0.4800 | offer_size_bucket/large:calibration_far_from_r45;offer_to_market_cap/high_float:calibration_far_from_r45 |
| r48_segment_scale_convex_tiered_085_070 | 17 | 1 | false | 0.3000 | offer_size_bucket/large:calibration_far_from_r45 |
| r48_segment_scale_convex_tiered_100_070 | 17 | 2 | false | 0.4800 | offer_size_bucket/large:calibration_far_from_r45;offer_to_market_cap/high_float:calibration_far_from_r45 |
| r48_segment_scale_focus_s18_b55 | 17 | 1 | false | 0.3000 | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_public_high_085 | 17 | 0 | true | 0.0000 | segment_guard_pass_guarded_validation_segments_17 |
| r48_segment_scale_public_high_085_mid_100 | 17 | 0 | true | 0.0000 | segment_guard_pass_guarded_validation_segments_17 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 17 | 0 | true | 0.0000 | segment_guard_pass_guarded_validation_segments_17 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 17 | 0 | true | 0.0000 | segment_guard_pass_guarded_validation_segments_17 |
| r48_segment_scale_s12_b35 | 17 | 1 | false | 0.3000 | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_s18_b50 | 17 | 1 | false | 0.3000 | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_s24_b45 | 17 | 1 | false | 0.3000 | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45 |

## Train Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r40_topk_boundary_demand_batch_tail_alpha | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 634.43 | 614.05 |
| r41_sparse_gated_r40_alpha | 119 | 0.3738 | 0.7143 | 0.5058 | 0.6591 | 0.5357 | 540.18 | 605.77 |
| r45_ev_scale_95_reference | 119 | 0.3738 | 0.7143 | 0.5058 | 0.6591 | 0.5357 | 527.87 | 592.81 |
| r48_segment_scale_convex_custom_085_100 | 119 | 0.3989 | 0.6807 | 0.4825 | 0.6136 | 0.6786 | 565.76 | 541.45 |
| r48_segment_scale_convex_floor_070 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 514.35 | 509.65 |
| r48_segment_scale_convex_floor_085 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 542.67 | 525.15 |
| r48_segment_scale_convex_floor_100 | 119 | 0.3989 | 0.6807 | 0.4825 | 0.6136 | 0.6786 | 573.06 | 546.50 |
| r48_segment_scale_convex_tiered_085_070 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 542.67 | 525.15 |
| r48_segment_scale_convex_tiered_100_070 | 119 | 0.3989 | 0.6807 | 0.4825 | 0.6136 | 0.6786 | 573.06 | 546.50 |
| r48_segment_scale_focus_s18_b55 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 467.40 | 480.90 |
| r48_segment_scale_public_high_085 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 468.04 | 481.40 |
| r48_segment_scale_public_high_085_mid_100 | 119 | 0.3989 | 0.6807 | 0.4740 | 0.6136 | 0.6786 | 484.00 | 497.39 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 119 | 0.3989 | 0.6807 | 0.4740 | 0.6136 | 0.6786 | 513.93 | 514.89 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 119 | 0.3989 | 0.6807 | 0.4870 | 0.6136 | 0.6786 | 495.36 | 499.68 |
| r48_segment_scale_s12_b35 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 467.59 | 481.33 |
| r48_segment_scale_s18_b50 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 467.40 | 480.90 |
| r48_segment_scale_s24_b45 | 119 | 0.3989 | 0.6807 | 0.5734 | 0.6591 | 0.6786 | 467.40 | 480.90 |

## Test Variant Diagnostics

| variant | selected_scales | override_rows | mean_scale | min_scale | max_scale | topk_r40 | topk_actual | removed_fp_r40 | sacrificed_winners_r40 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r48_segment_scale_convex_custom_085_100 | 2 | 52 | 0.8314 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_convex_floor_070 | 2 | 52 | 0.6729 | 0.4000 | 0.7000 | 1.0000 | 0.7333 | 0 | 0 |
| r48_segment_scale_convex_floor_085 | 2 | 52 | 0.7890 | 0.4000 | 0.8500 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_convex_floor_100 | 2 | 52 | 0.9050 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_convex_tiered_085_070 | 2 | 52 | 0.7890 | 0.4000 | 0.8500 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_convex_tiered_100_070 | 2 | 52 | 0.9050 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_focus_s18_b55 | 2 | 47 | 0.5728 | 0.4000 | 0.6351 | 1.0000 | 0.7333 | 0 | 0 |
| r48_segment_scale_public_high_085 | 2 | 51 | 0.7320 | 0.4000 | 0.8500 | 0.8667 | 0.8667 | 2 | 0 |
| r48_segment_scale_public_high_085_mid_100 | 2 | 51 | 0.7950 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 2 | 52 | 0.8031 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 2 | 51 | 0.7950 | 0.4000 | 1.0000 | 0.9333 | 0.8000 | 1 | 0 |
| r48_segment_scale_s12_b35 | 4 | 50 | 0.5529 | 0.4000 | 0.5925 | 1.0000 | 0.7333 | 0 | 0 |
| r48_segment_scale_s18_b50 | 2 | 47 | 0.5728 | 0.4000 | 0.6351 | 1.0000 | 0.7333 | 0 | 0 |
| r48_segment_scale_s24_b45 | 2 | 47 | 0.5728 | 0.4000 | 0.6351 | 1.0000 | 0.7333 | 0 | 0 |

## Test Segment Guard Summary

| variant | guarded_segments | failures | pass | reason |
|---|---:|---:|---|---|
| r48_segment_scale_convex_custom_085_100 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_convex_floor_070 | 26 | 3 | false | public_demand_bucket/high:calibration_worse_than_r40;public_demand_bucket/mid:calibration_worse_than_r40;same_batch_offer_share/small_share:calibration_worse_than_r40 |
| r48_segment_scale_convex_floor_085 | 26 | 1 | false | public_demand_bucket/mid:calibration_worse_than_r40 |
| r48_segment_scale_convex_floor_100 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_convex_tiered_085_070 | 26 | 1 | false | public_demand_bucket/mid:calibration_worse_than_r40 |
| r48_segment_scale_convex_tiered_100_070 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_focus_s18_b55 | 26 | 3 | false | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_public_high_085 | 26 | 1 | false | public_demand_bucket/mid:calibration_worse_than_r40 |
| r48_segment_scale_public_high_085_mid_100 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_public_high_085_mid_100_large_070 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_public_high_085_mid_100_small_085 | 26 | 0 | true | segment_guard_pass_guarded_test_segments_26 |
| r48_segment_scale_s12_b35 | 26 | 3 | false | public_demand_bucket/high:calibration_worse_than_r40;public_demand_bucket/mid:calibration_worse_than_r40;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_s18_b50 | 26 | 3 | false | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45 |
| r48_segment_scale_s24_b45 | 26 | 3 | false | public_demand_bucket/high:calibration_worse_than_r40;calibration_far_from_r45;public_demand_bucket/mid:calibration_worse_than_r40;same_batch_offer_share/small_share:calibration_worse_than_r40;calibration_far_from_r45 |

## Selected Segment Scales

| segment | bucket | count | batches | raw_scale | shrunk_scale | confidence | net_lift | port_lift | score |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| same_batch_count | two_to_three | 29 | 13 | 1.00 | 0.6351 | 0.3919 | 16.40 | 175.73 | 68.87 |
| ipo_market_phase | hot_top_tail | 39 | 29 | 0.90 | 0.5300 | 0.2600 | 2.55 | 39.87 | 10.36 |

## Segment Audit

| split | segment | bucket | count | guarded | pass | r40_topk | r48_topk | r40_net | r48_net | r40_port | r48_port | reason |
|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| test | allocation_mechanism | unknown | 53 | true | true | 0.7333 | 0.8000 | 386.88 | 295.51 | 510.40 | 339.77 | segment_guard_pass |
| test | industry | Advanced hardware and software | 11 | true | true | 0.0000 | 0.0000 | 288.57 | 220.49 | 288.57 | 220.49 | segment_guard_pass |
| test | industry | Advanced materials | 1 | false | true | 0.0000 | 0.0000 | 2.25 | 2.91 | 2.25 | 2.91 | sample_below_guard_floor |
| test | industry | Application Software | 1 | false | true | 0.0000 | 0.0000 | 806.92 | 427.67 | 806.92 | 427.67 | sample_below_guard_floor |
| test | industry | Auto Parts & Equipment | 1 | false | true | 0.0000 | 0.0000 | 1863.86 | 1481.53 | 1863.86 | 1481.53 | sample_below_guard_floor |
| test | industry | Battery Products | 1 | false | true | 0.0000 | 0.0000 | 604.78 | 384.11 | 604.78 | 384.11 | sample_below_guard_floor |
| test | industry | Beauty & Toiletries Products Retail | 1 | false | true | 0.0000 | 0.0000 | 350.47 | 350.47 | 350.47 | 350.47 | sample_below_guard_floor |
| test | industry | Biotechnology - Biopharmaceuticals | 1 | false | true | 0.0000 | 0.0000 | 147.71 | 101.53 | 147.71 | 101.53 | sample_below_guard_floor |
| test | industry | Biotechnology - Medical Devices | 1 | false | true | 0.0000 | 0.0000 | 101.47 | 197.77 | 101.47 | 197.77 | sample_below_guard_floor |
| test | industry | Biotechnology - Pharmaceuticals | 4 | true | true | 0.0000 | 0.0000 | 651.86 | 438.79 | 651.86 | 438.79 | segment_guard_pass |
| test | industry | CCUS / Low-carbon products | 1 | false | true | 0.0000 | 0.0000 | 67.05 | 74.36 | 67.05 | 74.36 | sample_below_guard_floor |
| test | industry | Computer Storage & Peripherals | 2 | false | true | 0.0000 | 0.0000 | 652.24 | 649.09 | 652.24 | 649.09 | sample_below_guard_floor |
| test | industry | Electrical Components & Equipment | 2 | false | true | 0.0000 | 0.0000 | 155.70 | 75.64 | 155.70 | 75.64 | sample_below_guard_floor |
| test | industry | Electronic Equipment & Instruments | 1 | false | true | 0.0000 | 0.0000 | 0.43 | 19.88 | 0.43 | 19.88 | sample_below_guard_floor |
| test | industry | Health Care Equipment | 2 | false | true | 0.0000 | 0.0000 | 56.81 | 62.42 | 56.81 | 62.42 | sample_below_guard_floor |
| test | industry | IT Consulting & Other Services | 2 | false | true | 0.0000 | 0.0000 | 263.06 | 167.62 | 263.06 | 167.62 | sample_below_guard_floor |
| test | industry | Industrial Machinery | 1 | false | true | 0.0000 | 0.0000 | 106.76 | 86.12 | 106.76 | 86.12 | sample_below_guard_floor |
| test | industry | Leisure Products | 2 | false | true | 0.0000 | 0.0000 | 219.70 | 202.80 | 219.70 | 202.80 | sample_below_guard_floor |
| test | industry | Metal & Glass & Plastic Packaging | 1 | false | true | 0.0000 | 0.0000 | 0.44 | 0.40 | 0.44 | 0.40 | sample_below_guard_floor |
| test | industry | New energy and environmental protection | 1 | false | true | 0.0000 | 0.0000 | 1848.53 | 2022.06 | 1848.53 | 2022.06 | sample_below_guard_floor |
| test | industry | Next-generation information technology | 3 | false | true | 0.0000 | 0.0000 | 78.07 | 149.15 | 78.07 | 149.15 | sample_below_guard_floor |
| test | industry | Offshore wind power equipment | 1 | false | true | 0.0000 | 0.0000 | 323.72 | 205.61 | 323.72 | 205.61 | sample_below_guard_floor |
| test | industry | Packaged Foods | 1 | false | true | 0.0000 | 0.0000 | 862.22 | 456.98 | 862.22 | 456.98 | sample_below_guard_floor |
| test | industry | Pharmaceuticals | 1 | false | true | 0.0000 | 0.0000 | 27.23 | 31.26 | 27.23 | 31.26 | sample_below_guard_floor |
| test | industry | Printed Circuit Boards | 2 | false | true | 0.0000 | 0.0000 | 392.94 | 305.87 | 392.94 | 305.87 | sample_below_guard_floor |
| test | industry | Semiconductors & Semiconductor Equipment | 5 | true | true | 1.0000 | 1.0000 | 691.56 | 384.32 | 589.07 | 305.49 | segment_guard_pass |
| test | industry | Smartphone | 1 | false | true | 0.0000 | 0.0000 | 110.27 | 16.73 | 110.27 | 16.73 | sample_below_guard_floor |
| test | industry | Telecommunications & Networking Equipment | 2 | false | true | 0.0000 | 0.0000 | 163.03 | 163.03 | 163.03 | 163.03 | sample_below_guard_floor |
| test | ipo_market_phase | hot | 17 | true | true | 0.8333 | 1.0000 | 433.81 | 305.83 | 631.16 | 260.24 | segment_guard_pass |
| test | ipo_market_phase | hot_top_tail | 36 | true | true | 0.6667 | 0.6667 | 364.72 | 290.63 | 468.39 | 367.44 | segment_guard_pass |
| test | margin_demand_bucket | unknown | 53 | true | true | 0.7333 | 0.8000 | 386.88 | 295.51 | 510.40 | 339.77 | segment_guard_pass |
| test | market_state | hot | 53 | true | true | 0.7333 | 0.8000 | 386.88 | 295.51 | 510.40 | 339.77 | segment_guard_pass |
| test | offer_size_bucket | large | 11 | true | true | 1.0000 | 1.0000 | 446.40 | 389.47 | 380.88 | 358.45 | segment_guard_pass |
| test | offer_size_bucket | medium | 40 | true | true | 0.6364 | 0.7273 | 368.29 | 273.01 | 478.70 | 287.71 | segment_guard_pass |
| test | offer_size_bucket | small | 2 | false | true | 0.0000 | 0.0000 | 431.33 | 228.69 | 431.33 | 228.69 | sample_below_guard_floor |
| test | offer_to_market_cap | high_float | 42 | true | true | 0.7273 | 0.8182 | 371.07 | 307.39 | 470.52 | 330.19 | segment_guard_pass |
| test | offer_to_market_cap | mid_float | 9 | true | true | 0.0000 | 0.0000 | 505.57 | 279.17 | 505.57 | 279.17 | segment_guard_pass |
| test | offer_to_market_cap | unknown | 2 | false | true | 0.0000 | 0.0000 | 184.88 | 119.48 | 184.88 | 119.48 | sample_below_guard_floor |
| test | public_demand_bucket | extreme | 18 | true | true | 1.0000 | 1.0000 | 119.33 | 112.48 | 111.01 | 106.21 | segment_guard_pass |
| test | public_demand_bucket | high | 12 | true | true | 1.0000 | 1.0000 | 369.21 | 379.93 | 402.74 | 412.66 | segment_guard_pass |
| test | public_demand_bucket | low | 8 | true | true | 0.0000 | 0.0000 | 775.34 | 493.88 | 775.34 | 493.88 | segment_guard_pass |
| test | public_demand_bucket | mid | 8 | true | true | 0.0000 | 0.0000 | 148.19 | 148.19 | 148.19 | 148.19 | segment_guard_pass |
| test | public_demand_bucket | unknown | 7 | true | true | 0.0000 | 0.0000 | 934.00 | 563.07 | 1143.61 | 684.14 | segment_guard_pass |
| test | same_batch_count | crowded | 8 | true | true | 1.0000 | 1.0000 | 229.65 | 166.15 | 665.06 | 429.15 | segment_guard_pass |
| test | same_batch_count | single | 16 | true | true | 0.0000 | 0.0000 | 410.21 | 343.29 | 410.21 | 343.29 | segment_guard_pass |
| test | same_batch_count | two_to_three | 29 | true | true | 0.6923 | 0.7692 | 417.38 | 304.83 | 609.90 | 321.70 | segment_guard_pass |
| test | same_batch_offer_share | lead_share | 33 | true | true | 0.2500 | 0.5000 | 450.31 | 345.91 | 468.38 | 313.72 | segment_guard_pass |
| test | same_batch_offer_share | mid_share | 14 | true | true | 0.6667 | 0.6667 | 345.19 | 232.65 | 433.78 | 279.65 | segment_guard_pass |
| test | same_batch_offer_share | small_share | 6 | true | true | 1.0000 | 1.0000 | 135.29 | 164.94 | 89.95 | 110.35 | segment_guard_pass |
| test | specialist_18c | false | 53 | true | true | 0.7333 | 0.8000 | 386.88 | 295.51 | 510.40 | 339.77 | segment_guard_pass |
| test | sponsor_score | mid | 13 | true | true | 1.0000 | 1.0000 | 176.84 | 142.78 | 185.43 | 140.35 | segment_guard_pass |
| test | sponsor_score | strong | 40 | true | true | 0.7778 | 0.8889 | 455.15 | 345.14 | 551.96 | 366.43 | segment_guard_pass |
| train | allocation_mechanism | unknown | 119 | true | false | 0.6591 | 0.6136 | 634.43 | 484.00 | 614.05 | 497.39 | ev_rank_materially_below_r40 |
| train | industry | Advanced hardware and software | 9 | true | true | 0.0000 | 0.0000 | 365.70 | 376.24 | 365.70 | 376.24 | segment_guard_pass |
| train | industry | Advertising | 1 | false | true | 0.0000 | 0.0000 | 844.96 | 844.96 | 844.96 | 844.96 | sample_below_guard_floor |
| train | industry | Aluminum | 2 | false | true | 0.0000 | 0.0000 | 969.39 | 465.32 | 969.39 | 465.32 | sample_below_guard_floor |
| train | industry | Application Software | 2 | false | true | 0.0000 | 0.0000 | 395.06 | 166.93 | 395.06 | 166.93 | sample_below_guard_floor |
| train | industry | Auto Parts & Equipment | 3 | false | true | 0.0000 | 0.0000 | 187.45 | 187.46 | 187.45 | 187.46 | sample_below_guard_floor |
| train | industry | Automobile Manufacturers | 2 | false | true | 0.0000 | 0.0000 | 89.09 | 56.01 | 89.09 | 56.01 | sample_below_guard_floor |
| train | industry | Battery Products | 4 | false | true | 0.0000 | 0.0000 | 1170.38 | 965.68 | 1170.38 | 965.68 | sample_below_guard_floor |
| train | industry | Beauty & Toiletries Products and Services | 2 | false | true | 0.0000 | 0.0000 | 132.48 | 69.88 | 132.48 | 69.88 | sample_below_guard_floor |
| train | industry | Beverages (Non-alcoholic) | 4 | false | true | 0.0000 | 0.0000 | 846.16 | 543.45 | 846.16 | 543.45 | sample_below_guard_floor |
| train | industry | Biotechnology - Medical Devices | 1 | false | true | 0.0000 | 0.0000 | 35.21 | 25.43 | 35.21 | 25.43 | sample_below_guard_floor |
| train | industry | Biotechnology - Pharmaceuticals | 16 | true | true | 0.0000 | 0.0000 | 1011.34 | 848.91 | 1011.34 | 848.91 | segment_guard_pass |
| train | industry | Building Construction | 1 | false | true | 0.0000 | 0.0000 | 45.34 | 45.34 | 45.34 | 45.34 | sample_below_guard_floor |
| train | industry | Children's and Infant Products | 2 | false | true | 0.0000 | 0.0000 | 154.85 | 116.53 | 154.85 | 116.53 | sample_below_guard_floor |
| train | industry | Commercial & Professional Services | 1 | false | true | 0.0000 | 0.0000 | 1243.43 | 659.02 | 1243.43 | 659.02 | sample_below_guard_floor |
| train | industry | Computer Storage & Peripherals | 1 | false | true | 0.0000 | 0.0000 | 157.71 | 157.71 | 157.71 | 157.71 | sample_below_guard_floor |
| train | industry | Consumer Electronics | 1 | false | true | 0.0000 | 0.0000 | 463.03 | 463.03 | 463.03 | 463.03 | sample_below_guard_floor |
| train | industry | Diversified Chemicals | 2 | false | true | 0.0000 | 0.0000 | 550.25 | 304.76 | 550.25 | 304.76 | sample_below_guard_floor |
| train | industry | Diversified Metals & Minerals | 4 | false | true | 0.0000 | 0.0000 | 211.39 | 218.97 | 211.39 | 218.97 | sample_below_guard_floor |
| train | industry | Education Services | 1 | false | true | 0.0000 | 0.0000 | 49.74 | 81.88 | 49.74 | 81.88 | sample_below_guard_floor |
| train | industry | Electrical Components & Equipment | 2 | false | true | 0.0000 | 0.0000 | 82.19 | 74.16 | 82.19 | 74.16 | sample_below_guard_floor |
| train | industry | Food Additives | 2 | false | true | 0.0000 | 0.0000 | 183.07 | 180.33 | 183.07 | 180.33 | sample_below_guard_floor |
| train | industry | Gold & Precious Metals | 1 | false | true | 0.0000 | 0.0000 | 1296.17 | 1296.17 | 1296.17 | 1296.17 | sample_below_guard_floor |
| train | industry | Health Care Services | 6 | false | true | 0.0000 | 0.0000 | 433.80 | 598.61 | 433.80 | 598.61 | sample_below_guard_floor |
| train | industry | Health Care Supplies | 1 | false | true | 0.0000 | 0.0000 | 1433.53 | 1430.54 | 1433.53 | 1430.54 | sample_below_guard_floor |
| train | industry | Heavy Electrical Equipment | 1 | false | true | 0.0000 | 0.0000 | 1573.36 | 890.28 | 1573.36 | 890.28 | sample_below_guard_floor |
| train | industry | Household Appliances | 2 | false | true | 0.0000 | 0.0000 | 274.63 | 250.91 | 274.63 | 250.91 | sample_below_guard_floor |
| train | industry | Hypermarkets, Supermarkets & Convenience Stores | 1 | false | true | 0.0000 | 0.0000 | 47.15 | 18.86 | 47.15 | 18.86 | sample_below_guard_floor |
| train | industry | Industrial Machinery | 1 | false | true | 0.0000 | 0.0000 | 11.01 | 11.01 | 11.01 | 11.01 | sample_below_guard_floor |
| train | industry | Investment Banking & Brokerage | 1 | false | true | 0.0000 | 0.0000 | 2158.56 | 6.58 | 2158.56 | 6.58 | sample_below_guard_floor |
| train | industry | Investment Holdings & Assets Management | 1 | false | true | 0.0000 | 0.0000 | 295.98 | 295.98 | 295.98 | 295.98 | sample_below_guard_floor |
| train | industry | Leisure Products | 2 | false | true | 0.0000 | 0.0000 | 2.92 | 1.61 | 2.92 | 1.61 | sample_below_guard_floor |
| train | industry | Life & Health Insurance | 1 | false | true | 0.0000 | 0.0000 | 1248.92 | 521.08 | 1248.92 | 521.08 | sample_below_guard_floor |
| train | industry | Multi-line Insurance | 1 | false | true | 0.0000 | 0.0000 | 209.20 | 185.55 | 209.20 | 185.55 | sample_below_guard_floor |
| train | industry | New energy and environmental protection | 1 | false | true | 0.0000 | 0.0000 | 332.29 | 441.77 | 332.29 | 441.77 | sample_below_guard_floor |
| train | industry | Next-generation information technology | 3 | false | true | 0.0000 | 0.0000 | 646.50 | 617.93 | 646.50 | 617.93 | sample_below_guard_floor |
| train | industry | Packaged Foods | 3 | false | true | 0.0000 | 0.0000 | 511.88 | 239.60 | 511.88 | 239.60 | sample_below_guard_floor |
| train | industry | Paper Packaging | 1 | false | true | 0.0000 | 0.0000 | 1040.08 | 1070.44 | 1040.08 | 1070.44 | sample_below_guard_floor |
| train | industry | Personal Products | 1 | false | true | 0.0000 | 0.0000 | 429.39 | 429.39 | 429.39 | 429.39 | sample_below_guard_floor |
| train | industry | Pharmaceuticals | 5 | false | true | 0.0000 | 0.0000 | 69.92 | 66.90 | 69.92 | 66.90 | sample_below_guard_floor |
| train | industry | Poultry, Meat and Seafood | 1 | false | true | 0.0000 | 0.0000 | 411.45 | 316.78 | 411.45 | 316.78 | sample_below_guard_floor |
| train | industry | Printed Circuit Boards | 1 | false | true | 0.0000 | 0.0000 | 1587.21 | 1587.21 | 1587.21 | 1587.21 | sample_below_guard_floor |
| train | industry | Restaurants | 2 | false | true | 0.0000 | 0.0000 | 459.72 | 459.72 | 459.72 | 459.72 | sample_below_guard_floor |
| train | industry | Semiconductors & Semiconductor Equipment | 7 | false | true | 0.0000 | 0.0000 | 1887.50 | 1295.44 | 1789.96 | 1159.75 | sample_below_guard_floor |
| train | industry | Smartphone | 1 | false | true | 0.0000 | 0.0000 | 1.36 | 1.01 | 1.36 | 1.01 | sample_below_guard_floor |
| train | industry | Systems Software | 1 | false | true | 0.0000 | 0.0000 | 241.14 | 241.14 | 241.14 | 241.14 | sample_below_guard_floor |
| train | industry | Telecommunication Services | 2 | false | true | 0.0000 | 0.0000 | 873.27 | 354.32 | 873.27 | 354.32 | sample_below_guard_floor |
| train | industry | Telecommunications & Networking Equipment | 1 | false | true | 0.0000 | 0.0000 | 166.94 | 166.94 | 166.94 | 166.94 | sample_below_guard_floor |
| train | industry | Tourism | 1 | false | true | 0.0000 | 0.0000 | 138.51 | 124.57 | 138.51 | 124.57 | sample_below_guard_floor |
| train | industry | Trucking | 3 | false | true | 1.0000 | 1.0000 | 989.49 | 364.40 | 966.46 | 517.87 | sample_below_guard_floor |
| train | industry | Watch & Jewellery | 2 | false | true | 0.0000 | 0.0000 | 71.91 | 88.27 | 71.91 | 88.27 | sample_below_guard_floor |
| train | industry | e-Commerce & Internet Services | 1 | false | true | 0.0000 | 0.0000 | 2.31 | 1.95 | 2.31 | 1.95 | sample_below_guard_floor |
| train | ipo_market_phase | cold | 18 | true | false | 0.4000 | 0.4000 | 868.02 | 562.61 | 268.73 | 236.68 | ev_rank_materially_below_r40 |
| train | ipo_market_phase | hot | 38 | true | true | 0.7222 | 0.7222 | 530.31 | 469.97 | 564.14 | 529.62 | segment_guard_pass |
| train | ipo_market_phase | hot_top_tail | 52 | true | false | 0.7500 | 0.6250 | 364.39 | 278.75 | 312.55 | 254.67 | top_k_materially_below_r40;ev_rank_materially_below_r40 |
| train | ipo_market_phase | neutral | 11 | true | true | 0.0000 | 0.0000 | 1888.40 | 1374.08 | 1888.40 | 1374.08 | segment_guard_pass |
| train | margin_demand_bucket | unknown | 119 | true | false | 0.6591 | 0.6136 | 634.43 | 484.00 | 614.05 | 497.39 | ev_rank_materially_below_r40 |
| train | market_state | cold | 18 | true | false | 0.4000 | 0.4000 | 868.02 | 562.61 | 268.73 | 236.68 | ev_rank_materially_below_r40 |
| train | market_state | hot | 90 | true | false | 0.7353 | 0.6765 | 434.44 | 359.49 | 406.89 | 357.78 | ev_rank_materially_below_r40 |
| train | market_state | neutral | 11 | true | true | 0.0000 | 0.0000 | 1888.40 | 1374.08 | 1888.40 | 1374.08 | segment_guard_pass |
| train | offer_size_bucket | large | 33 | true | true | 0.5000 | 0.5000 | 902.33 | 648.48 | 623.41 | 499.07 | segment_guard_pass |
| train | offer_size_bucket | medium | 71 | true | false | 0.6923 | 0.6154 | 606.28 | 475.78 | 645.35 | 501.89 | top_k_materially_below_r40;ev_rank_materially_below_r40 |
| train | offer_size_bucket | small | 15 | true | true | 1.0000 | 1.0000 | 178.29 | 161.05 | 180.15 | 160.25 | segment_guard_pass |
| train | offer_to_market_cap | high_float | 100 | true | false | 0.6842 | 0.6316 | 619.75 | 457.49 | 582.94 | 469.12 | ev_rank_materially_below_r40 |
| train | offer_to_market_cap | mid_float | 16 | true | true | 0.0000 | 0.0000 | 473.20 | 395.71 | 339.90 | 281.46 | segment_guard_pass |
| train | offer_to_market_cap | unknown | 3 | false | true | 0.0000 | 0.0000 | 1983.39 | 1838.41 | 1983.39 | 1838.41 | sample_below_guard_floor |
| train | public_demand_bucket | extreme | 26 | true | true | 1.0000 | 1.0000 | 180.28 | 163.18 | 187.48 | 169.70 | segment_guard_pass |
| train | public_demand_bucket | high | 25 | true | true | 0.6667 | 0.6667 | 237.98 | 251.52 | 263.25 | 279.01 | segment_guard_pass |
| train | public_demand_bucket | low | 35 | true | true | 0.3750 | 0.3750 | 1382.00 | 873.57 | 1169.79 | 822.20 | segment_guard_pass |
| train | public_demand_bucket | mid | 33 | true | true | 0.7500 | 0.7500 | 499.70 | 499.70 | 531.25 | 531.25 | segment_guard_pass |
| train | same_batch_count | crowded | 29 | true | true | 0.5833 | 0.5833 | 776.87 | 499.56 | 272.87 | 228.62 | segment_guard_pass |
| train | same_batch_count | single | 52 | true | true | 0.0000 | 0.0000 | 717.39 | 554.49 | 717.39 | 554.49 | segment_guard_pass |
| train | same_batch_count | two_to_three | 38 | true | false | 0.6875 | 0.6250 | 412.19 | 375.65 | 406.11 | 412.62 | ev_rank_materially_below_r40 |
| train | same_batch_offer_share | lead_share | 72 | true | true | 1.0000 | 1.0000 | 700.58 | 515.08 | 705.76 | 517.66 | segment_guard_pass |
| train | same_batch_offer_share | mid_share | 23 | true | true | 0.5000 | 0.5000 | 787.19 | 678.20 | 378.11 | 376.02 | segment_guard_pass |
| train | same_batch_offer_share | small_share | 24 | true | true | 0.6667 | 0.6667 | 289.57 | 204.63 | 150.59 | 131.70 | segment_guard_pass |
| train | specialist_18c | false | 119 | true | false | 0.6591 | 0.6136 | 634.43 | 484.00 | 614.05 | 497.39 | ev_rank_materially_below_r40 |
| train | sponsor_score | mid | 22 | true | true | 1.0000 | 1.0000 | 321.24 | 267.56 | 336.74 | 277.69 | segment_guard_pass |
| train | sponsor_score | strong | 97 | true | true | 0.5938 | 0.5938 | 705.46 | 533.09 | 688.60 | 535.47 | segment_guard_pass |

## Diagnostic Best Test Segment Failures

| split | segment | bucket | count | guarded | pass | r40_topk | r48_topk | r40_net | r48_net | r40_port | r48_port | reason |
|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| test | public_demand_bucket | mid | 8 | true | false | 0.0000 | 0.0000 | 148.19 | 219.83 | 148.19 | 219.83 | calibration_worse_than_r40 |

## Next Step

Treat R48 as a research-only train-set segmented EV calibration. It may become a promotion candidate only if the train/test guard and the unseen test segment guard both pass; do not promote or publish automatically.
