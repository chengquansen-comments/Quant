# V18 正式只读挂单检阅

北京时间 2026-12-23 08:10 起，用户直接指定 Z3.V18-u50@0.1.0 为 Z3.73-20 的正式加密报价参考。Z3.84-risk-50 保持影子。原版仅留作对照，V7 不变。已错过的首挂、旧计划和旧委托不追溯改价。历史验收仍未通过，执行延迟和回撤限制未过，PBO、DSR 与独立前瞻证据不足。

## 核验与报价

沿用 [仓位和对账流程](z3-shadow84.md) 及其 Python 环境。核实最新已完成纽约共同收盘、相邻正式目标、统一账户权益、实仓、在途、成交、V7 退出和净差额。读取 research_champions 下的 active_z3.json、active_z3_review_execution.json、active_z3_shadow.json 及底层 active_z2_review_execution.json。Z2 明确检阅仍用其原登记。仓位版本文件中的 execution_source 记录历史基础函数，当前正式报价由独立的 Z3 执行登记决定。

```powershell
python -B -X utf8 -m tools.soxs_template.z3_official
python -B -X utf8 -m tools.soxs_template.z3_shadow84
python -B -X utf8 -m tools.soxs_template.z3_execution_v18 verify
python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch status
python -B -X utf8 -m tools.soxs_template.z3_execution_v18 status
```

验证失败时列出缺口，不转用其他报价冒充正式价。通过上一流程准备本机私有请求。每笔加密买入增加 position_quantity，以合约标的数量填写该币已经核实的实际持有多头。净差额已扣在途影响，库存字段不含未成交买单。不得用目标反推持仓，不得把未知仓位写成零。以下是字段示例，不能用作实单。

```json
{"day":"YYYY-MM-DD","account_ms":0,"reconciled":true,"orders":[{"symbol":"ETHUSDT","side":"BUY","quantity":"0.01","position_quantity":"0","reduce_only":false,"signal_date":"YYYY-MM-DD"}]}
```

使用 `python -B -X utf8 -m tools.soxs_template.z3_execution_v18 plan <私有请求路径>` 一次，同时生成原版与影子记录。输出 value.quotes 中的 v18 和 v18_usdt 是正式检阅参考，original 和 shadow 是对照，各自单列名义金额。只存在一笔净数量。检查 pending、state、status、book_valid、观测时间和到期时间。空值代表待核。盘前或已过首挂的预览不得标为实际首挂。V7 阶梯、卖出与资金分配遵守原来规则。

## 价格

- 首次建仓指该币实际库存为零。用 UTC 20:00 日切前 3 个完整 24 小时的最高与最低成交价比计算波动率，即对数振幅均方根除以 √(4 ln 2)。偏离为波动率乘 30%，限 0.10% 至 2%。按信号收盘标记价向下偏离，再与同阶段盘口保护后的原买价取低。
- 已有多仓且该币当期目标权重超过前一期 1e-12 以上时，原受保护买价向买一靠近 50%。其他买入保持原价。所有买价向下取整至价格步长。
- 卖出仅减多，按 Z3.84 沿用目标归零向卖一靠近 50%、目标下调未归零靠近 25%、其他不变，向上取整。
- 实时双边盘口须不超过 2 秒。历史回测以纽约共同收盘为 24 小时区间终点，采用成交价与阶段开价外一跳作为代理。实际检阅沿用既有 UTC 20:00 日线标记价锚和交易所盘口。夏冬时钟差异、真实排队和滑点均要留作前瞻观察。

## 观察与余量

沿用已有 z3_shadow84_watch first 与 opening 定时快照，不启动第二套采集。仅在首挂前已封存同一笔 V18 计划且满足原观察窗口时，z3_execution_v18 status 才能从同一盘口推导 V18。旧日志保留，不反推晋升前的正式报价。原观察器的 aligned_first 指原参考价对齐，不代表 V18 对齐。实单先用原观察器 link 绑定已核实身份，再 settle 和 status。最后用 z3_execution_v18 status 输出 V18 的首挂、条件开盘报价与单独模拟成交。未核实、缺少盘口或分钟数据时记待核。

首挂为北京时间 08:00，当期下一纽约常规开盘仅核验原委托未成交余量，保留原首挂分类。基准价仍按原标记价锚偏离 0.50%，重新套用 V18 与当前盘口。已核对原单后在开盘首分钟使用 `python -B -X utf8 -m tools.soxs_template.z3_execution_v18 working <私有余量请求路径>`。请求含 account_ms 及 order。后者需有 signal_date、symbol、side、order_id、verified_original、time_in_force、status、submitted_at（含时区）、original_quantity、executed_quantity 与 price。必须来自本轮已核实 GTX 原单，verified_original 仅核实后才可填 true。reprice_quantity 为零时无重报建议。只有核实的原数量减累计成交数量允许列为余量。美股休市不重报。次日北京 08:00 到期，复核过期单及实仓后等下一有效决策。无跨周末续挂。

所有入口只读，无自动委托。任何真实提交、撤销、重试和改价仍需当次授权，并严格遵守根目录 Maker、盘口、限价范围和原单对账约束。V18 参考价不替代首笔真实委托买一或卖一规则。私有记录仅在本机留存。
