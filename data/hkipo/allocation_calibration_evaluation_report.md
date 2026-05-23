# HKIPO Allocation Calibration Evaluation

## Overview

- total_rows: 5149
- evaluated_rows: 5149
- skipped_rows: 0
- production_model: weighted_ladder_history
- best_model: weighted_ladder_history
- production_model_still_best: true
- best_vs_rule_mae_improvement_pct: 15.99%
- best_vs_prod_mae_improvement_pct: 0.00%

## Model Metrics

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 5149 | 0.02578543 | 0.08491032 | -0.02578292 | 0.02782557 | 0.00204265 | 0 | 5149 |
| bucket_empirical | 5149 | 0.02570425 | 0.08312368 | -0.00359763 | 0.02782557 | 0.02422794 | 5014 | 135 |
| weighted_ladder_history | 5149 | 0.02166232 | 0.08129844 | -0.01089571 | 0.02782557 | 0.01692986 | 5014 | 135 |
| weighted_ladder_history_v2 | 5149 | 0.02243345 | 0.08147132 | -0.00859015 | 0.02782557 | 0.01923542 | 5014 | 135 |

## Bucket Tuning Recommendations

| bucket | count | production_model | production_mae | best_model | best_mae | improvement | promote | recommendation |
|---|---:|---|---:|---|---:|---:|---|---|
| mid_demand:large_application:B:b_mid | 265 | weighted_ladder_history | 0.02202995 | rule_only | 0.01509444 | 31.48% | true | evaluate_bucket_override |
| extreme_demand:small_application:A | 747 | weighted_ladder_history | 0.00338923 | weighted_ladder_history_v2 | 0.00337798 | 0.33% | false | keep_production_model |
| extreme_demand:medium_application:A | 212 | weighted_ladder_history | 0.00033261 | weighted_ladder_history_v2 | 0.00033230 | 0.09% | false | keep_production_model |
| low_demand:small_application:A | 610 | weighted_ladder_history | 0.08885840 | weighted_ladder_history | 0.08885840 | 0.00% | false | keep_production_model |
| mid_demand:medium_application:A | 184 | weighted_ladder_history | 0.00351908 | weighted_ladder_history | 0.00351908 | 0.00% | false | keep_production_model |
| extreme_demand:large_application:B:b_top | 35 | weighted_ladder_history | 0.00012506 | weighted_ladder_history | 0.00012506 | 0.00% | false | keep_production_model |
| low_demand:large_application:B:b_head | 32 | weighted_ladder_history | 0.07675703 | weighted_ladder_history | 0.07675703 | 0.00% | false | keep_production_model |
| high_demand:large_application:B:b_top | 33 | weighted_ladder_history | 0.00054673 | weighted_ladder_history | 0.00054673 | 0.00% | false | keep_production_model |
| mid_demand:large_application:A | 98 | weighted_ladder_history | 0.00290831 | weighted_ladder_history | 0.00290831 | 0.00% | false | keep_production_model |
| high_demand:small_application:A | 660 | weighted_ladder_history | 0.00672272 | weighted_ladder_history | 0.00672272 | 0.00% | false | keep_production_model |
| low_demand:medium_application:A | 171 | weighted_ladder_history | 0.05072316 | weighted_ladder_history | 0.05072316 | 0.00% | false | keep_production_model |
| low_demand:large_application:B:b_top | 32 | weighted_ladder_history | 0.07576953 | weighted_ladder_history | 0.07576953 | 0.00% | false | keep_production_model |
| mid_demand:large_application:B:b_head | 30 | weighted_ladder_history | 0.00537826 | weighted_ladder_history | 0.00537826 | 0.00% | false | keep_production_model |
| high_demand:large_application:B:b_mid | 268 | weighted_ladder_history | 0.00058206 | weighted_ladder_history | 0.00058206 | 0.00% | false | keep_production_model |
| low_demand:large_application:A | 113 | weighted_ladder_history | 0.05278986 | weighted_ladder_history | 0.05278986 | 0.00% | false | keep_production_model |
| high_demand:medium_application:A | 184 | weighted_ladder_history | 0.00113225 | weighted_ladder_history | 0.00113225 | 0.00% | false | keep_production_model |
| high_demand:large_application:B:b_head | 34 | weighted_ladder_history | 0.00086405 | weighted_ladder_history | 0.00086405 | 0.00% | false | keep_production_model |
| high_demand:large_application:A | 129 | weighted_ladder_history | 0.00062651 | weighted_ladder_history | 0.00062651 | 0.00% | false | keep_production_model |
| extreme_demand:large_application:B:b_head | 38 | weighted_ladder_history | 0.00019330 | weighted_ladder_history | 0.00019330 | 0.00% | false | keep_production_model |
| low_demand:large_application:B:b_mid | 277 | weighted_ladder_history | 0.04105946 | weighted_ladder_history | 0.04105946 | 0.00% | false | keep_production_model |
| mid_demand:small_application:A | 593 | weighted_ladder_history | 0.01980685 | weighted_ladder_history | 0.01980685 | 0.00% | false | keep_production_model |
| mid_demand:large_application:B:b_top | 29 | weighted_ladder_history | 0.00491941 | weighted_ladder_history | 0.00491941 | 0.00% | false | keep_production_model |
| extreme_demand:large_application:A | 147 | weighted_ladder_history | 0.00029458 | weighted_ladder_history | 0.00029458 | 0.00% | false | keep_production_model |
| extreme_demand:large_application:B:b_mid | 228 | weighted_ladder_history | 0.00015619 | weighted_ladder_history | 0.00015619 | 0.00% | false | keep_production_model |

## By demand

### extreme_demand

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1407 | 0.00244320 | 0.00705447 | -0.00244320 | 0.00246621 | 0.00002301 | 0 | 1407 |
| bucket_empirical | 1407 | 0.00205365 | 0.00642987 | -0.00104266 | 0.00246621 | 0.00142355 | 1368 | 39 |
| weighted_ladder_history | 1407 | 0.00191393 | 0.00645547 | -0.00140256 | 0.00246621 | 0.00106366 | 1368 | 39 |
| weighted_ladder_history_v2 | 1407 | 0.00191206 | 0.00638604 | -0.00124574 | 0.00246621 | 0.00122047 | 1368 | 39 |
### high_demand

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1308 | 0.00449290 | 0.01029602 | -0.00449285 | 0.00455399 | 0.00006113 | 0 | 1308 |
| bucket_empirical | 1308 | 0.00457839 | 0.00873122 | 0.00097181 | 0.00455399 | 0.00552580 | 1271 | 37 |
| weighted_ladder_history | 1308 | 0.00376878 | 0.00815159 | -0.00007610 | 0.00455399 | 0.00447788 | 1271 | 37 |
| weighted_ladder_history_v2 | 1308 | 0.00408375 | 0.00817803 | 0.00059418 | 0.00455399 | 0.00514817 | 1271 | 37 |
### low_demand

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1235 | 0.08317012 | 0.16155703 | -0.08316015 | 0.09124605 | 0.00808590 | 0 | 1235 |
| bucket_empirical | 1235 | 0.08247764 | 0.15870008 | -0.01419700 | 0.09124605 | 0.07704906 | 1220 | 15 |
| weighted_ladder_history | 1235 | 0.06890434 | 0.15481581 | -0.03926551 | 0.09124605 | 0.05198054 | 1220 | 15 |
| weighted_ladder_history_v2 | 1235 | 0.07100301 | 0.15522998 | -0.03240893 | 0.09124605 | 0.05883712 | 1220 | 15 |
### mid_demand

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1199 | 0.01729758 | 0.06247641 | -0.01729711 | 0.01764672 | 0.00034961 | 0 | 1199 |
| bucket_empirical | 1199 | 0.01802610 | 0.05999033 | -0.00066305 | 0.01764672 | 0.01698366 | 1155 | 44 |
| weighted_ladder_history | 1199 | 0.01569636 | 0.05978862 | -0.00461730 | 0.01764672 | 0.01302941 | 1155 | 44 |
| weighted_ladder_history_v2 | 1199 | 0.01650485 | 0.05969782 | -0.00269400 | 0.01764672 | 0.01495272 | 1155 | 44 |

## By application_amount

### large_application

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1788 | 0.01610305 | 0.06993590 | -0.01609581 | 0.01757185 | 0.00147604 | 0 | 1788 |
| bucket_empirical | 1788 | 0.01953056 | 0.07239822 | 0.00097586 | 0.01757185 | 0.01854771 | 1744 | 44 |
| weighted_ladder_history | 1788 | 0.01623121 | 0.06998732 | -0.00394128 | 0.01757185 | 0.01363057 | 1744 | 44 |
| weighted_ladder_history_v2 | 1788 | 0.01720214 | 0.07064663 | -0.00201985 | 0.01757185 | 0.01555200 | 1744 | 44 |
### medium_application

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 751 | 0.01408361 | 0.06115128 | -0.01408361 | 0.01645529 | 0.00237167 | 0 | 751 |
| bucket_empirical | 751 | 0.01524524 | 0.07089674 | -0.00438038 | 0.01645529 | 0.01207491 | 723 | 28 |
| weighted_ladder_history | 751 | 0.01278298 | 0.06809116 | -0.00830354 | 0.01645529 | 0.00815175 | 723 | 28 |
| weighted_ladder_history_v2 | 751 | 0.01321474 | 0.06934317 | -0.00740890 | 0.01645529 | 0.00904639 | 723 | 28 |
### small_application

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 2610 | 0.03578550 | 0.09897861 | -0.03578550 | 0.03812164 | 0.00233614 | 0 | 2610 |
| bucket_empirical | 2610 | 0.03294306 | 0.09270448 | -0.00650551 | 0.03812164 | 0.03161613 | 2547 | 63 |
| weighted_ladder_history | 2610 | 0.02793787 | 0.09137523 | -0.01640576 | 0.03812164 | 0.02171588 | 2547 | 63 |
| weighted_ladder_history_v2 | 2610 | 0.02866979 | 0.09105996 | -0.01343108 | 0.03812164 | 0.02469056 | 2547 | 63 |

## By allocation_pool

### A

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 3848 | 0.02874081 | 0.08869462 | -0.02873938 | 0.03104187 | 0.00230249 | 0 | 3848 |
| bucket_empirical | 3848 | 0.02725904 | 0.08615253 | -0.00593596 | 0.03104187 | 0.02510591 | 3743 | 105 |
| weighted_ladder_history | 3848 | 0.02310090 | 0.08450998 | -0.01383959 | 0.03104187 | 0.01720228 | 3743 | 105 |
| weighted_ladder_history_v2 | 3848 | 0.02373463 | 0.08457171 | -0.01154882 | 0.03104187 | 0.01949305 | 3743 | 105 |
### B

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1301 | 0.01704423 | 0.07257149 | -0.01703853 | 0.01831265 | 0.00127413 | 0 | 1301 |
| bucket_empirical | 1301 | 0.02110562 | 0.07343760 | 0.00331850 | 0.01831265 | 0.02163116 | 1271 | 30 |
| weighted_ladder_history | 1301 | 0.01740739 | 0.07095385 | -0.00218852 | 0.01831265 | 0.01612414 | 1271 | 30 |
| weighted_ladder_history_v2 | 1301 | 0.01858493 | 0.07151884 | 0.00016077 | 0.01831265 | 0.01847342 | 1271 | 30 |

## By b_position

### b_head

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 134 | 0.02254258 | 0.08582022 | -0.02254258 | 0.02449312 | 0.00195054 | 0 | 134 |
| bucket_empirical | 134 | 0.02453543 | 0.08900427 | 0.00076446 | 0.02449312 | 0.02525758 | 130 | 4 |
| weighted_ladder_history | 134 | 0.01980818 | 0.08527164 | -0.00824584 | 0.02449312 | 0.01624727 | 130 | 4 |
| weighted_ladder_history_v2 | 134 | 0.02074134 | 0.08595264 | -0.00557100 | 0.02449312 | 0.01892212 | 130 | 4 |
### b_mid

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1038 | 0.01584650 | 0.06877234 | -0.01584396 | 0.01693759 | 0.00109363 | 0 | 1038 |
| bucket_empirical | 1038 | 0.02017556 | 0.06855261 | 0.00393501 | 0.01693759 | 0.02087260 | 1016 | 22 |
| weighted_ladder_history | 1038 | 0.01676591 | 0.06653949 | -0.00065317 | 0.01693759 | 0.01628442 | 1016 | 22 |
| weighted_ladder_history_v2 | 1038 | 0.01802239 | 0.06706115 | 0.00164786 | 0.01693759 | 0.01858545 | 1016 | 22 |
### b_top

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 129 | 0.02097030 | 0.08606782 | -0.02093324 | 0.02295714 | 0.00202390 | 0 | 129 |
| bucket_empirical | 129 | 0.02502659 | 0.09136527 | 0.00101080 | 0.02295714 | 0.02396794 | 125 | 4 |
| weighted_ladder_history | 129 | 0.02007525 | 0.08714778 | -0.00825061 | 0.02295714 | 0.01470652 | 125 | 4 |
| weighted_ladder_history_v2 | 129 | 0.02087148 | 0.08788996 | -0.00585126 | 0.02295714 | 0.01710587 | 125 | 4 |
### none

| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 3848 | 0.02874081 | 0.08869462 | -0.02873938 | 0.03104187 | 0.00230249 | 0 | 3848 |
| bucket_empirical | 3848 | 0.02725904 | 0.08615253 | -0.00593596 | 0.03104187 | 0.02510591 | 3743 | 105 |
| weighted_ladder_history | 3848 | 0.02310090 | 0.08450998 | -0.01383959 | 0.03104187 | 0.01720228 | 3743 | 105 |
| weighted_ladder_history_v2 | 3848 | 0.02373463 | 0.08457171 | -0.01154882 | 0.03104187 | 0.01949305 | 3743 | 105 |
