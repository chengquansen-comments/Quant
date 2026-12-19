# Z3.62 逐日结算与 Z3.59 至 Z3.61 休市授权

本页为分窗与历史输入索引。分别从 10 万 USDT 起算。校验 48 条原策略路径的全部共同收盘净值，补充非共同日估值。逐日库存变化、资金费、交易费及 V7 入账独立复核。所有价格和成交均为研究模拟，未操作实际账户。

## 冻结规则

共同日不改原策略。非共同日按 UTC 20 收盘定加密目标，次日北京 08 首挂，24 小时到期，遇美股常规开盘仅按原报价规则改加密余量。周末与工作日休市按信号日期划分，周日信号在北京周一早晨挂单。V7 不发新委托，原有待成交退出单不能提前释放额度。每个窗口单独复利，历史与原生窗口不拼接。

- 59 以 Z3.51-b60 为底，休市时更新临时与周保护后的加密目标，使用最新权益和冻结分仓系数，BTC 空头不因休市额外放大。
- 60 在 59 之上，按休市账户相对上轮收益除以此前 252 个共同日组合波动率，经 tanh 变换后每日最多调整 5 点、累计不超过 20 点，下一共同日重置。
- 61 冻结共同日权益及分腿的原方向上限，只准退出或恢复，不能将某腿释放的额度交给其他腿。p50、p75、p100 为每轮调整目标差额的百分比，零目标一次退出。
- 2024-02-06 至 2025-09-30 共 189 个新增日。59-p75 周末单独放行相对 b60 终值 +17.57%／+10.41%，仅工作日休市 −0.84%／−1.58%，只重挂旧目标 +1.09%／+2.29%。移除 2024-08-02 和 2025-01-17 后两个休市段，剩 +10.20%／+1.54%。最强贡献区间跨 2024-05-20 至 2025-05-09，整体撤销后 −5.17%／−7.20%。主窗八块 PBO 51.43%，其他窗口未复现主窗收益优势。

## 归档与修复记录

首次构建信号时参数结构不符，修复后运行。扩展到全历史时发现 SOL 两个月度包缺少五天，另取有校验值的日包，不插值。全窗尾部多截一条 V7 收益后更正；超出最高保证金档位时停止，另立 0.1.1 只允许已验证分档内的新增名义。保留下列原始失败记录。

原规则对账　[report.md](report.md) · [protocol.json](protocol.json) · [results.json](results.json) · [ledger.json](ledger.json) · [backtest.html](../../backtest_catalog/z3-calendar_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-calendar_20261219/backtest_record.json)

指标生成　[report.md](../z3-holiday-inputs_20261219/report.md) · [protocol.json](../z3-holiday-inputs_20261219/protocol.json) · [results.json](../z3-holiday-inputs_20261219/results.json) · [ledger.json](../z3-holiday-inputs_20261219/ledger.json) · [backtest.html](../../backtest_catalog/z3-holiday-inputs_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-inputs_20261219/backtest_record.json)

扩展主窗　[report.md](../z3-holiday-expanded_20261219/report.md) · [protocol.json](../z3-holiday-expanded_20261219/protocol.json) · [results.json](../z3-holiday-expanded_20261219/results.json) · [ledger.json](../z3-holiday-expanded_20261219/ledger.json) · [backtest.html](../../backtest_catalog/z3-holiday-expanded_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-expanded_20261219/backtest_record.json)

早期窗口　[report.md](../z3-holiday-early_20261219/report.md) · [protocol.json](../z3-holiday-early_20261219/protocol.json) · [results.json](../z3-holiday-early_20261219/results.json) · [ledger.json](../z3-holiday-early_20261219/ledger.json) · [backtest.html](../../backtest_catalog/z3-holiday-early_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-early_20261219/backtest_record.json)

七合约窗口　[report.md](../z3-holiday-native_20261219/report.md) · [protocol.json](../z3-holiday-native_20261219/protocol.json) · [results.json](../z3-holiday-native_20261219/results.json) · [ledger.json](../z3-holiday-native_20261219/ledger.json) · [backtest.html](../../backtest_catalog/z3-holiday-native_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-native_20261219/backtest_record.json)

额外反证　[report.md](../z3-holiday-check_20261219/report.md) · [protocol.json](../z3-holiday-check_20261219/protocol.json) · [results.json](../z3-holiday-check_20261219/results.json) · [ledger.json](../z3-holiday-check_20261219/ledger.json) · [backtest.html](../../backtest_catalog/z3-holiday-check_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-check_20261219/backtest_record.json)

输入结构修复前　[protocol.json](../z3-holiday-signals_20261219/protocol.json) · [failed_run.json](../z3-holiday-signals_20261219/failed_run.json) · [source.py](../z3-holiday-signals_20261219/source.py) · [backtest.html](../../backtest_catalog/z3-holiday-signals_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-signals_20261219/backtest_record.json)

分钟覆盖检查失败　[protocol.json](../z3-holiday-continuous_20261219/protocol.json) · [failed_run.json](../z3-holiday-continuous_20261219/failed_run.json) · [source.py](../z3-holiday-continuous_20261219/source.py) · [tape.py](../z3-holiday-continuous_20261219/tape.py) · [backtest.html](../../backtest_catalog/z3-holiday-continuous_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-continuous_20261219/backtest_record.json)

日收益尾部切片失败　[protocol.json](../z3-holiday-continuous-verified_20261219/protocol.json) · [failed_run.json](../z3-holiday-continuous-verified_20261219/failed_run.json) · [source.py](../z3-holiday-continuous-verified_20261219/source.py) · [backtest.html](../../backtest_catalog/z3-holiday-continuous-verified_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-continuous-verified_20261219/backtest_record.json)

拟仓超出最高分档　[protocol.json](../z3-holiday-long_20261219/protocol.json) · [failed_run.json](../z3-holiday-long_20261219/failed_run.json) · [source.py](../z3-holiday-long_20261219/source.py) · [backtest.html](../../backtest_catalog/z3-holiday-long_20261219/backtest.html) · [backtest_record.json](../../backtest_catalog/z3-holiday-long_20261219/backtest_record.json)

原始行情地址与资金费　[receipts.json](../z3-calendar-inputs_20261219/receipts.json) · [supplement.json](../z3-calendar-inputs_20261219/supplement.json) · [funds.json](../z3-calendar-inputs_20261219/funds.json)

复现程序　[z3_calendar.py](../../../../../tools/soxs_template/z3_calendar.py) · [z3_calendar_check.py](../../../../../tools/soxs_template/z3_calendar_check.py) · [z3_holiday.py](../../../../../tools/soxs_template/z3_holiday.py) · [z3_holiday_check.py](../../../../../tools/soxs_template/z3_holiday_check.py) · [z3_calendar_inputs.py](../../../../../tools/soxs_template/z3_calendar_inputs.py) · [z3_calendar_supplement.py](../../../../../tools/soxs_template/z3_calendar_supplement.py) · [z3_calendar_funds.py](../../../../../tools/soxs_template/z3_calendar_funds.py) · [z3_calendar_tape.py](../../../../../tools/soxs_template/z3_calendar_tape.py) · [z3_capacity_calendar.py](../../../../../tools/soxs_template/z3_capacity_calendar.py) · [z3_holiday_continuous.py](../../../../../tools/soxs_template/z3_holiday_continuous.py) · [z3_holiday_full.py](../../../../../tools/soxs_template/z3_holiday_full.py) · [z3_calendar_report.py](../../../../../tools/soxs_template/z3_calendar_report.py) · [z3_calendar_csv.py](../../../../../tools/soxs_template/z3_calendar_csv.py)
